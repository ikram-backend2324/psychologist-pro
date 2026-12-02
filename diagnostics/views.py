import csv

import segno
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .models import Methodology, Submission, TestLink
from .scoring import collect_answers, describe, score

SESSION_KEY = "diag_results"


def can_manage(user):
    return user.is_authenticated and (user.is_superuser or getattr(user, "role", "") in ("psychologist", "admin"))


def _published():
    return Methodology.objects.filter(is_published=True).annotate(question_count=Count("questions"))


def catalog(request):
    items = _published()
    area = request.GET.get("area", "")
    query = request.GET.get("q", "").strip()
    counts = {row["area"]: row["n"] for row in items.values("area").annotate(n=Count("id", distinct=True))}
    areas = [{"code": c, "label": l, "count": counts.get(c, 0)} for c, l in Methodology.Area.choices if counts.get(c)]
    if area:
        items = items.filter(area=area)
    if query:
        items = items.filter(Q(title__icontains=query) | Q(summary__icontains=query) | Q(method_author__icontains=query))
    return render(request, "diagnostics/catalog.html", {
        "items": items, "areas": areas, "area": area, "query": query,
        "total": sum(counts.values()), "can_manage": can_manage(request.user),
    })


def detail(request, slug):
    m = get_object_or_404(_published(), slug=slug)
    return render(request, "diagnostics/detail.html", {
        "m": m, "scales": m.scales.all(), "can_manage": can_manage(request.user),
    })


def _take(request, m, link=None):
    questions = list(m.questions.select_related("methodology"))
    errors = {}
    form = {"name": "", "group": "", "age": ""}
    if request.method == "POST":
        answers, complete = collect_answers(m, request.POST)
        if link:
            form = {k: request.POST.get(k, "").strip()[:160] for k in form}
            if not form["name"]:
                errors["name"] = _("Please enter your name.")
        if not complete:
            errors["answers"] = _("Please answer every question.")
        if not errors:
            age = form["age"]
            sub = Submission.objects.create(
                methodology=m, link=link,
                user=request.user if request.user.is_authenticated else None,
                respondent_name=form["name"], group_name=form["group"][:100],
                age=int(age) if age.isdigit() and int(age) < 120 else None,
                answers=answers, raw=score(m, answers),
            )
            if link and not link.show_result:
                return render(request, "diagnostics/thanks.html", {"m": m, "link": link})
            seen = request.session.get(SESSION_KEY, [])
            request.session[SESSION_KEY] = (seen + [sub.pk])[-50:]
            return redirect("diagnostics:result", pk=sub.pk)
    return render(request, "diagnostics/take.html", {
        "m": m, "link": link, "questions": questions, "errors": errors, "form": form,
    })


@login_required
def take(request, slug):
    m = get_object_or_404(_published(), slug=slug)
    if not m.is_self_test and not can_manage(request.user):
        messages.info(request, _("This test is taken through a psychologist's group link."))
        return redirect(m)
    return _take(request, m)


def take_link(request, token):
    link = get_object_or_404(TestLink.objects.select_related("methodology", "owner"), token=token)
    if not link.is_active or not link.methodology.is_published:
        return render(request, "diagnostics/closed.html", {"link": link}, status=410)
    return _take(request, link.methodology, link)


def _allowed_submission(request, pk):
    sub = get_object_or_404(Submission.objects.select_related("methodology", "link", "user"), pk=pk)
    user = request.user
    allowed = (
        user.is_authenticated and (user.is_superuser or getattr(user, "role", "") == "admin" or sub.user_id == user.id
                                   or (sub.link and sub.link.owner_id == user.id))
    ) or pk in request.session.get(SESSION_KEY, [])
    if not allowed:
        raise PermissionDenied
    return sub


def result(request, pk):
    sub = _allowed_submission(request, pk)
    user = request.user
    is_specialist = user.is_authenticated and sub.link and sub.link.owner_id == user.id
    return render(request, "diagnostics/result.html", {
        "sub": sub, "m": sub.methodology, "rows": describe(sub), "is_specialist": is_specialist,
    })


def result_pdf(request, pk):
    from .pdf import build_pdf

    sub = _allowed_submission(request, pk)
    data = build_pdf(sub, describe(sub), request.build_absolute_uri("/"))
    response = HttpResponse(data, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="ruhiyat-result-{sub.pk}.pdf"'
    return response


@login_required
def links(request):
    if not can_manage(request.user):
        raise PermissionDenied
    if request.method == "POST":
        m = get_object_or_404(_published(), pk=request.POST.get("methodology"))
        title = request.POST.get("title", "").strip()[:160] or m.title
        link = TestLink.objects.create(owner=request.user, methodology=m, title=title, show_result=bool(request.POST.get("show_result")))
        messages.success(request, _("The link is ready. Send it to your group."))
        return redirect("diagnostics:link_detail", pk=link.pk)
    mine = TestLink.objects.filter(owner=request.user).select_related("methodology").annotate(n=Count("submissions"))
    return render(request, "diagnostics/links.html", {
        "links": mine, "methodologies": _published(), "selected": request.GET.get("m", ""),
    })


@login_required
def link_detail(request, pk):
    link = get_object_or_404(TestLink.objects.select_related("methodology"), pk=pk, owner=request.user)
    subs = list(link.submissions.all())
    for s in subs:
        s.rows = describe(s)
    if request.GET.get("export") == "csv":
        return _csv(link, subs)
    url = request.build_absolute_uri(link.get_absolute_url())
    qr = segno.make(url, error="m").svg_inline(scale=5, border=2, dark="#1f1147")
    scale_titles = [s.title for s in link.methodology.scales.all() if any(r["title"] == s.title for sub in subs for r in sub.rows)]
    return render(request, "diagnostics/link_detail.html", {
        "link": link, "subs": subs, "url": url, "qr": qr, "scale_titles": scale_titles,
    })


def _csv(link, subs):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="ruhiyat-{link.pk}.csv"'
    response.write("﻿")  # Excel opens UTF-8 correctly with a BOM
    writer = csv.writer(response)
    header = [_("Date"), _("Full name"), _("Class / group"), _("Age")]
    titles = [r["title"] for r in subs[0].rows] if subs else [_("Total score")]
    writer.writerow(header + titles + [_("Result")])
    for s in subs:
        by_title = {r["title"]: r for r in s.rows}
        writer.writerow(
            [timezone.localtime(s.created_at).strftime("%Y-%m-%d %H:%M"), s.display_name, s.group_name, s.age or ""]
            + [f'{by_title[t]["score"]}/{by_title[t]["max"]}' if t in by_title else "" for t in titles]
            + [s.rows[0]["label"]]
        )
    return response


@login_required
@require_POST
def link_toggle(request, pk):
    link = get_object_or_404(TestLink, pk=pk, owner=request.user)
    link.is_active = not link.is_active
    link.save(update_fields=["is_active"])
    messages.success(request, _("The link is open again.") if link.is_active else _("The link is closed. New answers are not accepted."))
    return redirect("diagnostics:link_detail", pk=pk)
