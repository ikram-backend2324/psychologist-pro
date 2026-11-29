from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TranslationAdmin, TranslationStackedInline, TranslationTabularInline

from .models import Band, Methodology, Question, Scale, Submission, TestLink


def is_platform_admin(user):
    return user.is_superuser or getattr(user, "role", None) == "admin"


def can_edit_methods(user):
    """Platform admins and verified psychologists maintain the methodology library."""
    return is_platform_admin(user) or (getattr(user, "role", None) == "psychologist" and getattr(user, "is_verified", False))


class ScaleInline(TranslationTabularInline):
    model = Scale
    extra = 0
    fields = ("order", "title")


class QuestionInline(TranslationTabularInline):
    model = Question
    extra = 0
    fields = ("order", "text", "scale", "reverse", "options")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "scale":
            obj_id = request.resolver_match.kwargs.get("object_id")
            kwargs["queryset"] = Scale.objects.filter(methodology_id=obj_id) if obj_id else Scale.objects.none()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class BandInline(TranslationStackedInline):
    model = Band
    extra = 0
    fields = (("scale", "min_score", "max_score", "level"), "label", "text")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "scale":
            obj_id = request.resolver_match.kwargs.get("object_id")
            kwargs["queryset"] = Scale.objects.filter(methodology_id=obj_id) if obj_id else Scale.objects.none()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Methodology)
class MethodologyAdmin(TranslationAdmin):
    list_display = ("icon", "title", "area", "method_author", "question_count", "is_self_test", "is_published", "order")
    list_display_links = ("icon", "title")
    list_editable = ("is_published", "order")
    list_filter = ("area", "is_published")
    search_fields = ("title", "method_author")
    inlines = [ScaleInline, QuestionInline, BandInline]
    fieldsets = (
        (None, {"fields": ("title", "area", "method_author", "summary", "icon", "color", "minutes", "order", "is_self_test", "is_published")}),
        (_("Texts"), {"fields": ("description", "instruction", "default_options", "sources")}),
    )

    @admin.display(description=_("questions"))
    def question_count(self, obj):
        return obj.questions.count()

    def has_module_permission(self, request):
        return can_edit_methods(request.user)

    def has_view_permission(self, request, obj=None):
        return can_edit_methods(request.user)

    has_add_permission = has_change_permission = has_view_permission

    def has_delete_permission(self, request, obj=None):
        return is_platform_admin(request.user)


@admin.register(TestLink)
class TestLinkAdmin(admin.ModelAdmin):
    list_display = ("title", "methodology", "owner", "is_active", "created_at")
    list_filter = ("is_active", "methodology")
    readonly_fields = ("token",)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if is_platform_admin(request.user) else qs.filter(owner=request.user)


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("display_name", "methodology", "group_name", "link", "created_at")
    list_filter = ("methodology",)
    readonly_fields = ("answers", "raw")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if is_platform_admin(request.user) else qs.filter(link__owner=request.user)
