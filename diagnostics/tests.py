from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User

from .models import Methodology, Submission, TestLink


class DiagnosticsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_diagnostics", verbosity=0)
        cls.pss = Methodology.objects.get(slug="pss-10-stress")
        cls.psy = User.objects.create_user("farida", password="pass12345", role="psychologist", is_verified=True)
        cls.client_user = User.objects.create_user("ali", password="pass12345")

    def answers(self, index):
        return {f"q{q.id}": index for q in self.pss.questions.all()}

    def test_seed_is_idempotent_and_drafts_hidden(self):
        call_command("seed_diagnostics", verbosity=0)
        self.assertEqual(Methodology.objects.filter(slug="pss-10-stress").count(), 1)
        self.assertEqual(self.pss.questions.count(), 10)
        page = self.client.get(reverse("diagnostics:catalog"))
        self.assertContains(page, "PSS-10")
        self.assertNotContains(page, "Boyko")
        self.assertEqual(self.client.get(reverse("diagnostics:detail", args=["boyko-empathy-level"])).status_code, 404)

    def test_reverse_scoring(self):
        # "Never" everywhere: 6 direct items give 0, 4 reversed items give 4 each.
        self.client.force_login(self.client_user)
        resp = self.client.post(reverse("diagnostics:take", args=[self.pss.slug]), self.answers(0))
        sub = Submission.objects.get()
        self.assertEqual(sub.raw["total"][:2], [16, 40])
        self.assertRedirects(resp, reverse("diagnostics:result", args=[sub.pk]))
        self.assertContains(self.client.get(resp.url), "16 / 40")
        pdf = self.client.get(reverse("diagnostics:result_pdf", args=[sub.pk]))
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertIn("attachment", pdf["Content-Disposition"])
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_incomplete_answers_rejected(self):
        self.client.force_login(self.client_user)
        data = self.answers(1)
        data.popitem()
        self.client.post(reverse("diagnostics:take", args=[self.pss.slug]), data)
        self.assertFalse(Submission.objects.exists())

    def test_group_link_flow_is_confidential(self):
        self.client.force_login(self.psy)
        resp = self.client.post(reverse("diagnostics:links"), {"methodology": self.pss.pk, "title": "201-guruh"})
        link = TestLink.objects.get()
        self.assertRedirects(resp, reverse("diagnostics:link_detail", args=[link.pk]))
        self.assertContains(self.client.get(resp.url), "<svg")  # QR code
        self.client.logout()

        # An anonymous student answers through the link and only sees a thank-you page.
        url = reverse("diagnostics:take_link", args=[link.token])
        self.assertEqual(self.client.get(url).status_code, 200)
        data = self.answers(4) | {"name": "Aziza", "group": "201", "age": "19"}
        resp = self.client.post(url, data)
        self.assertContains(resp, "💜")
        sub = Submission.objects.get()
        self.assertEqual(sub.raw["total"][:2], [24, 40])
        self.assertEqual(self.client.get(reverse("diagnostics:result", args=[sub.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("diagnostics:result_pdf", args=[sub.pk])).status_code, 403)

        # Another user cannot see it either; the owner can, and can export it.
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get(reverse("diagnostics:result", args=[sub.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("diagnostics:link_detail", args=[link.pk])).status_code, 404)
        self.client.force_login(self.psy)
        self.assertContains(self.client.get(reverse("diagnostics:link_detail", args=[link.pk])), "Aziza")
        csv = self.client.get(reverse("diagnostics:link_detail", args=[link.pk]) + "?export=csv")
        self.assertIn("Aziza", csv.content.decode("utf-8"))
        local = timezone.localtime(Submission.objects.get().created_at).strftime("%Y-%m-%d %H:%M")
        self.assertIn(local, csv.content.decode("utf-8"))  # local time, not UTC

        # Closing the link stops new answers.
        self.client.post(reverse("diagnostics:link_toggle", args=[link.pk]))
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 410)

    def test_link_with_visible_result_and_name_required(self):
        link = TestLink.objects.create(owner=self.psy, methodology=self.pss, title="A", show_result=True)
        url = reverse("diagnostics:take_link", args=[link.token])
        self.client.post(url, self.answers(2))
        self.assertFalse(Submission.objects.exists())
        resp = self.client.post(url, self.answers(2) | {"name": "Bek"})
        sub = Submission.objects.get()
        self.assertRedirects(resp, reverse("diagnostics:result", args=[sub.pk]))

    def test_only_psychologists_create_links(self):
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get(reverse("diagnostics:links")).status_code, 403)

    def test_pages_in_every_language(self):
        for lang in ("uz", "kaa", "ru", "en"):
            self.client.cookies["django_language"] = lang
            self.assertEqual(self.client.get(reverse("diagnostics:catalog")).status_code, 200)
            self.assertEqual(self.client.get(self.pss.get_absolute_url()).status_code, 200)

    def test_practice_page_shows_diagnostics(self):
        # The Android app's "Tests" tab opens /practice/, so the scientific tests must be listed there.
        page = self.client.get(reverse("core:practice"))
        self.assertContains(page, "PSS-10")
        self.assertContains(page, reverse("diagnostics:catalog"))
