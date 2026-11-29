import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from learning.models import COLOR_CHOICES, unique_slug


def parse_options(text):
    """“answer | points” per line -> [{index, label, points}]."""
    result = []
    for i, line in enumerate(l for l in (text or "").splitlines() if l.strip()):
        label, _sep, points = line.partition("|")
        try:
            value = int(points.strip())
        except ValueError:
            value = 0
        result.append({"index": i, "label": label.strip(), "points": value})
    return result


class Methodology(models.Model):
    """A scientific psychodiagnostic method (questionnaire) with scales and interpretation bands."""

    class Area(models.TextChoices):
        EI = "ei", _("Emotional intelligence")
        STRESS = "stress", _("Stress and anxiety")
        EMPATHY = "empathy", _("Empathy")
        PERSONALITY = "personality", _("Personality")
        OTHER = "other", _("Other")

    area = models.CharField(_("area"), max_length=20, choices=Area.choices, default=Area.EI)
    title = models.CharField(_("title"), max_length=200)
    slug = models.SlugField(_("slug"), max_length=90, unique=True, blank=True)
    method_author = models.CharField(_("author of the method"), max_length=200, blank=True)
    summary = models.CharField(_("short summary"), max_length=255)
    description = models.TextField(_("description"), blank=True)
    instruction = models.TextField(_("instruction for the respondent"), blank=True)
    default_options = models.TextField(
        _("answer options for every question"),
        blank=True,
        help_text=_("One option per line as “answer | points”. Used by every question that has no options of its own."),
    )
    icon = models.CharField(_("icon (emoji)"), max_length=8, default="🧩")
    color = models.CharField(_("color"), max_length=20, choices=COLOR_CHOICES, default="violet")
    minutes = models.PositiveSmallIntegerField(_("duration (minutes)"), default=10)
    sources = models.TextField(_("scientific sources"), blank=True, help_text=_("One book or article per line."))
    is_self_test = models.BooleanField(
        _("users can take it themselves"),
        default=True,
        help_text=_("If off, the test is only available through a psychologist's group link."),
    )
    is_published = models.BooleanField(_("published"), default=False)
    order = models.PositiveSmallIntegerField(_("order"), default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("methodology")
        verbose_name_plural = _("Methodologies")

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title_en or self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("diagnostics:detail", args=[self.slug])

    @property
    def source_list(self):
        return [line.strip() for line in self.sources.splitlines() if line.strip()]


class Scale(models.Model):
    methodology = models.ForeignKey(Methodology, on_delete=models.CASCADE, related_name="scales", verbose_name=_("methodology"))
    order = models.PositiveSmallIntegerField(_("order"), default=1)
    title = models.CharField(_("title"), max_length=160)
    description = models.TextField(_("description"), blank=True)

    class Meta:
        ordering = ["methodology", "order", "id"]
        verbose_name = _("scale")
        verbose_name_plural = _("scales")

    def __str__(self):
        return self.title


class Question(models.Model):
    methodology = models.ForeignKey(Methodology, on_delete=models.CASCADE, related_name="questions", verbose_name=_("methodology"))
    scale = models.ForeignKey(
        Scale, on_delete=models.SET_NULL, null=True, blank=True, related_name="questions", verbose_name=_("scale")
    )
    order = models.PositiveSmallIntegerField(_("order"), default=1)
    text = models.CharField(_("question"), max_length=400)
    options = models.TextField(
        _("answer options"),
        blank=True,
        help_text=_("Leave empty to use the methodology's options. One option per line as “answer | points”."),
    )
    reverse = models.BooleanField(_("reverse scored"), default=False)

    class Meta:
        ordering = ["methodology", "order", "id"]
        verbose_name = _("question")
        verbose_name_plural = _("questions")

    def __str__(self):
        return self.text

    @property
    def option_list(self):
        opts = parse_options(self.options or self.methodology.default_options)
        if self.reverse and opts:
            points = [o["points"] for o in opts]
            hi, lo = max(points), min(points)
            for o in opts:
                o["points"] = hi + lo - o["points"]
        return opts


class Band(models.Model):
    """Interpretation of a score range for one scale, or for the total when no scale is set."""

    class Level(models.TextChoices):
        LOW = "low", _("Low")
        MID = "mid", _("Medium")
        HIGH = "high", _("High")

    methodology = models.ForeignKey(Methodology, on_delete=models.CASCADE, related_name="bands", verbose_name=_("methodology"))
    scale = models.ForeignKey(
        Scale, on_delete=models.CASCADE, null=True, blank=True, related_name="bands",
        verbose_name=_("scale"), help_text=_("Empty = total score."),
    )
    min_score = models.IntegerField(_("from (points)"))
    max_score = models.IntegerField(_("to (points)"))
    level = models.CharField(_("color"), max_length=10, choices=Level.choices, default=Level.MID)
    label = models.CharField(_("result"), max_length=160)
    text = models.TextField(_("interpretation and recommendations"), blank=True)

    class Meta:
        ordering = ["methodology", "scale", "min_score"]
        verbose_name = _("result band")
        verbose_name_plural = _("result bands")

    def __str__(self):
        return f"{self.min_score}–{self.max_score}: {self.label}"


class TestLink(models.Model):
    """A shareable link a psychologist sends to a class, course or team."""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="diag_links", verbose_name=_("psychologist"))
    methodology = models.ForeignKey(Methodology, on_delete=models.CASCADE, related_name="links", verbose_name=_("methodology"))
    title = models.CharField(_("group name"), max_length=160)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    show_result = models.BooleanField(_("show the result to the respondent"), default=False)
    is_active = models.BooleanField(_("accepting answers"), default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("group link")
        verbose_name_plural = _("group links")

    def __str__(self):
        return f"{self.title} · {self.methodology}"

    def get_absolute_url(self):
        return reverse("diagnostics:take_link", args=[self.token])


class Submission(models.Model):
    methodology = models.ForeignKey(Methodology, on_delete=models.CASCADE, related_name="submissions", verbose_name=_("methodology"))
    link = models.ForeignKey(TestLink, on_delete=models.CASCADE, null=True, blank=True, related_name="submissions", verbose_name=_("group link"))
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="diag_submissions")
    respondent_name = models.CharField(_("full name"), max_length=160, blank=True)
    group_name = models.CharField(_("class / group"), max_length=100, blank=True)
    age = models.PositiveSmallIntegerField(_("age"), null=True, blank=True)
    answers = models.JSONField(default=dict)
    raw = models.JSONField(default=dict)  # {"total": [score, max], "scales": {scale_id: [score, max]}}
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("diagnostic result")
        verbose_name_plural = _("diagnostic results")

    def __str__(self):
        return f"{self.display_name} · {self.methodology}"

    @property
    def display_name(self):
        if self.respondent_name:
            return self.respondent_name
        return self.user.display_name if self.user else "—"
