from modeltranslation.translator import TranslationOptions, register

from .models import Band, Methodology, Question, Scale


@register(Methodology)
class MethodologyTR(TranslationOptions):
    fields = ("title", "summary", "description", "instruction", "default_options")


@register(Scale)
class ScaleTR(TranslationOptions):
    fields = ("title", "description")


@register(Question)
class QuestionTR(TranslationOptions):
    fields = ("text", "options")


@register(Band)
class BandTR(TranslationOptions):
    fields = ("label", "text")
