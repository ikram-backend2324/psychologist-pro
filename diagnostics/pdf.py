"""Server-side PDF report for a diagnostic result.

Built on the server (not with the browser's print dialog) so the PDF also downloads
inside the Android app's WebView. DejaVu Sans covers Latin Karakalpak/Uzbek letters and Cyrillic.
"""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.utils import timezone
from django.utils.translation import gettext as _
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONT_DIR = Path(__file__).resolve().parent / "fonts"
VIOLET, INK, MUTED, SOFT = colors.HexColor("#6C47FF"), colors.HexColor("#1F1147"), colors.HexColor("#6B6B80"), colors.HexColor("#F3F0FF")
LEVEL_COLORS = {"low": colors.HexColor("#F43F5E"), "mid": colors.HexColor("#6C47FF"), "high": colors.HexColor("#10B981")}
_registered = False


def _fonts():
    global _registered
    if not _registered:
        pdfmetrics.registerFont(TTFont("DejaVu", str(FONT_DIR / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu", boldItalic="DejaVu-Bold")
        _registered = True


def _style(name, size=10, color=INK, bold=False, space=4, leading=None):
    return ParagraphStyle(name, fontName="DejaVu-Bold" if bold else "DejaVu", fontSize=size, textColor=color,
                          leading=leading or size * 1.35, spaceAfter=space, alignment=TA_LEFT)


def _p(text, style):
    return Paragraph(escape(str(text)).replace("\n", "<br/>"), style)


def _bar(percent, color, width):
    filled = max(0.5, width * percent / 100)
    cells = [["", ""]] if percent < 100 else [[""]]
    widths = [filled, width - filled] if percent < 100 else [width]
    t = Table(cells, colWidths=widths, rowHeights=[3 * mm])
    style = [("BACKGROUND", (0, 0), (0, 0), color)]
    if percent < 100:
        style.append(("BACKGROUND", (1, 0), (1, 0), SOFT))
    t.setStyle(TableStyle(style + [("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return t


def build_pdf(sub, rows, site_url):
    _fonts()
    m = sub.methodology
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                            title=f"{_('Test result')} — {m.title}", author="Ruhiyat")
    width = doc.width
    brand, h1, sub_s = _style("brand", 12, VIOLET, True), _style("h1", 18, INK, True, 2), _style("sub", 10, MUTED)
    label, value = _style("label", 8, MUTED, space=0), _style("value", 10, INK, True, 0)
    row_title, body, small = _style("rt", 11, INK, True, 2), _style("body", 9.5, INK, leading=13.5), _style("small", 8, MUTED)

    story = [_p("Ruhiyat", brand), _p(_("Test result"), h1), _p(m.title + (f" · {m.method_author}" if m.method_author else ""), sub_s), Spacer(1, 4 * mm)]

    meta = [(_("Full name"), sub.display_name)]
    if sub.group_name:
        meta.append((_("Class / group"), sub.group_name))
    if sub.age:
        meta.append((_("Age"), sub.age))
    meta.append((_("Date"), timezone.localtime(sub.created_at).strftime("%d.%m.%Y %H:%M")))
    cells = [[[_p(k, label), _p(v, value)] for k, v in meta]]
    t = Table(cells, colWidths=[width / len(meta)] * len(meta))
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SOFT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story += [t, Spacer(1, 6 * mm)]

    for r in rows:
        color = LEVEL_COLORS.get(r["level"], VIOLET)
        head = Table([[_p(r["title"], row_title), _p(f'{r["score"]} / {r["max"]}', ParagraphStyle("sc", parent=_style("sc0", 11, color, True, 2), alignment=TA_RIGHT))]],
                     colWidths=[width * 0.78, width * 0.22])
        head.setStyle(TableStyle([("ALIGN", (1, 0), (1, 0), "RIGHT"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
        block = [head, _bar(r["percent"], color, width), Spacer(1, 2 * mm)]
        if r["label"]:
            block.append(_p(r["label"], _style("lb", 10, color, True, 2)))
        if r["text"]:
            block.append(_p(r["text"], body))
        block.append(Spacer(1, 5 * mm))
        story.append(KeepTogether(block))

    story += [Spacer(1, 2 * mm), _p(_("The result of a test is not a diagnosis. Discuss it with a psychologist."), small), _p(site_url, small)]

    def footer(canvas, _doc):
        canvas.saveState()
        canvas.setFont("DejaVu", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 10 * mm, f"Ruhiyat · {site_url}")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, str(canvas.getPageNumber()))
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
