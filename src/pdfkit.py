"""Small ReportLab layer for the PDF reports: cover, stat tiles, figures, tables, callouts."""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

INK = colors.HexColor("#191919")
INK2 = colors.HexColor("#666666")
BLUE = colors.HexColor("#257de0")
NAVY = colors.HexColor("#0e3d7e")
AQUA = colors.HexColor("#00b894")
HAIR = colors.HexColor("#e7e7e7")
WASH = colors.HexColor("#f4f8fe")
PLANE = colors.HexColor("#f7f8fa")
W, H = A4
MARGIN = 18 * mm
CONTENT_W = W - 2 * MARGIN

REG, BOLD, SEMI = "Helvetica", "Helvetica-Bold", "Helvetica-Bold"
_fonts = Path(r"C:\Windows\Fonts")
try:  # the same face as the dashboard when it is available
    pdfmetrics.registerFont(TTFont("UI", str(_fonts / "segoeui.ttf")))
    pdfmetrics.registerFont(TTFont("UI-Bold", str(_fonts / "segoeuib.ttf")))
    pdfmetrics.registerFont(TTFont("UI-Semi", str(_fonts / "seguisb.ttf")))
    pdfmetrics.registerFontFamily("UI", normal="UI", bold="UI-Bold", italic="UI", boldItalic="UI-Bold")
    REG, BOLD, SEMI = "UI", "UI-Bold", "UI-Semi"
except Exception:
    pass

S = {
    "h1": ParagraphStyle("h1", fontName=SEMI, fontSize=17, leading=22, textColor=INK, spaceBefore=4, spaceAfter=3),
    "kicker": ParagraphStyle("kicker", fontName=SEMI, fontSize=8.5, leading=11, textColor=BLUE, spaceAfter=1),
    "h2": ParagraphStyle("h2", fontName=SEMI, fontSize=12, leading=16, textColor=INK, spaceBefore=8, spaceAfter=3),
    "body": ParagraphStyle("body", fontName=REG, fontSize=9.6, leading=14.2, textColor=INK, spaceAfter=6, alignment=TA_LEFT),
    "small": ParagraphStyle("small", fontName=REG, fontSize=8.2, leading=11.5, textColor=INK2, spaceAfter=4),
    "cap": ParagraphStyle("cap", fontName=REG, fontSize=8.4, leading=11.8, textColor=INK2, spaceAfter=10),
    "bullet": ParagraphStyle("bullet", fontName=REG, fontSize=9.6, leading=14.2, textColor=INK, leftIndent=11,
                             bulletIndent=1, spaceAfter=3),
    "call": ParagraphStyle("call", fontName=REG, fontSize=9.6, leading=14.2, textColor=INK),
    "cell": ParagraphStyle("cell", fontName=REG, fontSize=8.4, leading=11, textColor=INK),
    "cellh": ParagraphStyle("cellh", fontName=SEMI, fontSize=8.2, leading=11, textColor=INK2),
    "tile_l": ParagraphStyle("tile_l", fontName=REG, fontSize=8, leading=10, textColor=INK2),
    "tile_v": ParagraphStyle("tile_v", fontName=SEMI, fontSize=16, leading=20, textColor=INK),
    "tile_d": ParagraphStyle("tile_d", fontName=REG, fontSize=7.6, leading=9.6, textColor=INK2),
}


class Report:
    def __init__(self, path: Path, title: str, subtitle: str, meta: list[str], footer: str):
        self.path, self.title, self.subtitle, self.meta, self.footer = Path(path), title, subtitle, meta, footer
        self.story: list = [NextPageTemplate("body"), PageBreak()]
        self.fig_no = 0

    # -- page furniture --
    def _cover(self, c, doc):
        c.saveState()
        c.setFillColor(NAVY)
        c.rect(0, 0, W, H, stroke=0, fill=1)
        # soft diagonal bands
        for i, (col, alpha) in enumerate(((BLUE, 0.55), (AQUA, 0.30), (colors.white, 0.06))):
            c.setFillColor(col, alpha=alpha)
            p = c.beginPath()
            y0 = H * (0.50 - i * 0.14)
            p.moveTo(0, y0); p.lineTo(W, y0 + 95 * mm); p.lineTo(W, y0 + 40 * mm); p.lineTo(0, y0 - 55 * mm); p.close()
            c.drawPath(p, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont(SEMI, 9.5)
        c.drawString(MARGIN, H - 26 * mm, "DATA ANALYSIS REPORT")
        y = H - 62 * mm
        for line in _wrap(self.title, SEMI, 31, CONTENT_W):
            c.setFont(SEMI, 31); c.drawString(MARGIN, y, line); y -= 37
        y -= 4
        c.setFillColor(colors.white, alpha=0.9)
        for line in _wrap(self.subtitle, REG, 12.5, CONTENT_W * 0.86):
            c.setFont(REG, 12.5); c.drawString(MARGIN, y, line); y -= 17.5
        y = 34 * mm
        c.setFont(REG, 9.5)
        for line in reversed(self.meta):
            c.drawString(MARGIN, y, line); y += 13.5
        c.restoreState()

    def _page(self, c, doc):
        c.saveState()
        c.setStrokeColor(HAIR); c.setLineWidth(0.6)
        c.line(MARGIN, 13 * mm, W - MARGIN, 13 * mm)
        c.setFont(REG, 7.6); c.setFillColor(INK2)
        c.drawString(MARGIN, 9 * mm, self.footer)
        c.drawRightString(W - MARGIN, 9 * mm, f"{doc.page - 1}")
        c.setFillColor(BLUE); c.rect(MARGIN, H - 11 * mm, 14 * mm, 1.2 * mm, stroke=0, fill=1)
        c.setFillColor(INK2); c.drawRightString(W - MARGIN, H - 11 * mm, self.title)
        c.restoreState()

    # -- content --
    def section(self, kicker: str, title: str, intro: str = "", new_page: bool = True):
        if new_page and len(self.story) > 2:
            self.story.append(PageBreak())
        self.story += [Paragraph(kicker.upper(), S["kicker"]), Paragraph(title, S["h1"])]
        if intro:
            self.story.append(Paragraph(intro, S["body"]))

    def h2(self, text: str):
        self.story.append(Paragraph(text, S["h2"]))

    def p(self, text: str):
        self.story.append(Paragraph(text, S["body"]))

    def small(self, text: str):
        self.story.append(Paragraph(text, S["small"]))

    def bullets(self, items: list[str]):
        for it in items:
            self.story.append(Paragraph(it, S["bullet"], bulletText="\u2022"))
        self.story.append(Spacer(1, 4))

    def space(self, h: float = 6):
        self.story.append(Spacer(1, h))

    def tiles(self, items: list[tuple[str, str, str]], per_row: int = 4):
        rows = [items[i:i + per_row] for i in range(0, len(items), per_row)]
        gap = 3 * mm
        cw = (CONTENT_W - gap * (per_row - 1)) / per_row
        for row in rows:
            cells, widths = [], []
            for i in range(per_row):
                if i < len(row):
                    l, v, d = row[i]
                    cells.append([Paragraph(l, S["tile_l"]), Paragraph(v, S["tile_v"]), Paragraph(d, S["tile_d"])])
                else:
                    cells.append("")
                widths.append(cw)
                if i < per_row - 1:
                    cells.append(""); widths.append(gap)
            t = Table([cells], colWidths=widths)
            style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 8),
                     ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 7),
                     ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]
            for i in range(len(row)):
                style += [("BOX", (i * 2, 0), (i * 2, 0), 0.6, HAIR), ("BACKGROUND", (i * 2, 0), (i * 2, 0), colors.white),
                          ("ROUNDEDCORNERS", [5, 5, 5, 5])]
            t.setStyle(TableStyle(style))
            self.story += [t, Spacer(1, gap)]

    def callout(self, html: str, color=BLUE):
        t = Table([["", Paragraph(html, S["call"])]], colWidths=[1.4 * mm, CONTENT_W - 1.4 * mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), color), ("BACKGROUND", (1, 0), (1, 0), WASH),
                               ("LEFTPADDING", (1, 0), (1, 0), 10), ("RIGHTPADDING", (1, 0), (1, 0), 10),
                               ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                               ("LEFTPADDING", (0, 0), (0, 0), 0), ("RIGHTPADDING", (0, 0), (0, 0), 0)]))
        self.story += [t, Spacer(1, 8)]

    def figure(self, path: Path, caption: str, width: float = CONTENT_W):
        self.fig_no += 1
        iw, ih = ImageReader(str(path)).getSize()
        img = Image(str(path), width=width, height=width * ih / iw)
        cap = Paragraph(f"<font name='{SEMI}' color='#191919'>Figure {self.fig_no}.</font> {caption}", S["cap"])
        self.story.append(KeepTogether([img, Spacer(1, 3), cap]))

    def table(self, header: list[str], rows: list[list], widths: list[float] | None = None, align_right_from: int = 1):
        data = [[Paragraph(str(h), S["cellh"]) for h in header]]
        for r in rows:
            data.append([Paragraph(str(v), S["cell"]) for v in r])
        if widths is None:
            widths = [CONTENT_W / len(header)] * len(header)
        else:
            total = sum(widths)
            widths = [w / total * CONTENT_W for w in widths]
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor("#c2c2c2")),
            ("LINEBELOW", (0, 1), (-1, -1), 0.4, HAIR),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        self.story += [t, Spacer(1, 10)]

    def build(self):
        doc = BaseDocTemplate(str(self.path), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                              topMargin=17 * mm, bottomMargin=18 * mm, title=self.title,
                              author="Abdulrahman Badawy", subject=self.subtitle)
        frame = Frame(MARGIN, 18 * mm, CONTENT_W, H - 35 * mm, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        doc.addPageTemplates([PageTemplate(id="cover", frames=[frame], onPage=self._cover),
                              PageTemplate(id="body", frames=[frame], onPage=self._page)])
        doc.build(self.story)
        return self.path


def _wrap(text: str, font: str, size: float, width: float) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if pdfmetrics.stringWidth(trial, font, size) <= width:
            cur = trial
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


# ---- Arabic edition ------------------------------------------------------------
# ReportLab does not shape or reorder Arabic, so the Arabic report is laid out as a
# right-to-left HTML page with the same look and printed to PDF by an installed
# Chromium browser (the one that already draws the figures).
_CSS = """
@page { size: A4; margin: 17mm 18mm 18mm 18mm;
        @bottom-right { content: "__FOOTER__"; font: 7.6pt "Segoe UI", Tahoma, sans-serif; color: #666; }
        @bottom-left { content: counter(page); font: 7.6pt "Segoe UI", Tahoma, sans-serif; color: #666; }
        @top-left { content: "__TITLE__"; font: 7.6pt "Segoe UI", Tahoma, sans-serif; color: #666; } }
@page :first { margin: 0; @bottom-right { content: none; } @bottom-left { content: none; } @top-left { content: none; } }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font-family: "Segoe UI", Tahoma, Arial, sans-serif; color: #191919; font-size: 10.4pt; line-height: 1.75; counter-reset: page 0; }
.cover { width: 210mm; height: 297mm; padding: 26mm 18mm 30mm; color: #fff; position: relative; overflow: hidden; page-break-after: always;
         background: linear-gradient(200deg, rgba(255,255,255,0.06) 0 30%, transparent 30%), linear-gradient(196deg, #0e3d7e 0 34%, #1d62b8 34% 52%, #1a8f9c 52% 66%, #0e3d7e 66%); }
.cover .k { font-size: 10.5pt; font-weight: 600; }
.cover h1 { font-size: 32pt; line-height: 1.4; font-weight: 600; margin: 30mm 0 6mm; }
.cover .s { font-size: 13.5pt; line-height: 1.8; max-width: 150mm; opacity: 0.92; }
.cover .m { position: absolute; bottom: 30mm; inset-inline-start: 18mm; font-size: 10pt; line-height: 1.9; }
.kicker { color: #257de0; font-size: 9pt; font-weight: 600; margin: 0; }
h2.sec { font-size: 17.5pt; font-weight: 600; margin: 0 0 2mm; line-height: 1.5; }
.sec-start { break-before: page; } .sec-start.first { break-before: auto; }
h3 { font-size: 12.5pt; font-weight: 600; margin: 4mm 0 1.5mm; break-after: avoid; }
h2.sec, .kicker { break-after: avoid; }
thead { display: table-header-group; break-after: avoid; } tbody tr:first-child { break-before: avoid; }
p { margin: 0 0 2.4mm; } p.small { font-size: 8.8pt; color: #666; }
ul { margin: 0 0 3mm; padding-inline-start: 5mm; } li { margin-bottom: 1.4mm; }
b { font-weight: 600; }
.tiles { display: grid; gap: 3mm; margin: 1mm 0 4mm; }
.tile { border: 0.6pt solid #e7e7e7; border-radius: 5pt; padding: 2.6mm 3mm 3mm; break-inside: avoid; }
.tile .l { font-size: 8.4pt; color: #666; line-height: 1.5; } .tile .v { font-size: 16pt; font-weight: 600; line-height: 1.5; } .tile .d { font-size: 8pt; color: #666; line-height: 1.5; }
.call { background: #f4f8fe; border-inline-start: 1.4mm solid var(--c, #257de0); padding: 3mm 4mm; margin: 1mm 0 4mm; break-inside: avoid; }
figure { margin: 0 0 4mm; break-inside: avoid; } figure img { width: 100%; display: block; }
figcaption { font-size: 8.8pt; color: #666; margin-top: 1mm; } figcaption b { color: #191919; }
table { width: 100%; border-collapse: collapse; margin: 0 0 4mm; font-size: 8.8pt; break-inside: auto; }
th { text-align: start; color: #666; font-weight: 600; border-bottom: 0.8pt solid #c2c2c2; padding: 1.4mm 1.4mm; }
td { border-bottom: 0.4pt solid #e7e7e7; padding: 1.4mm 1.4mm; } tr { break-inside: avoid; }
.ltr { direction: ltr; unicode-bidi: isolate; display: inline-block; }
"""


class HtmlReport:
    """Same calls as Report; writes a right-to-left HTML page and prints it to PDF."""

    LABELS = {"kicker": "تقرير تحليل بيانات", "figure": "الشكل"}

    def __init__(self, path: Path, title: str, subtitle: str, meta: list[str], footer: str):
        self.path, self.title, self.subtitle, self.meta, self.footer = Path(path), title, subtitle, meta, footer
        self.parts: list[str] = []
        self.fig_no = 0
        self._sections = 0

    def section(self, kicker: str, title: str, intro: str = "", new_page: bool = True):
        self._sections += 1
        first = " first" if (self._sections == 1 or not new_page) else ""
        self.parts.append(f"<div class='sec-start{first}'><p class='kicker'>{kicker}</p><h2 class='sec'>{title}</h2></div>")
        if intro:
            self.p(intro)

    def h2(self, text: str):
        self.parts.append(f"<h3>{text}</h3>")

    def p(self, text: str):
        self.parts.append(f"<p>{text}</p>")

    def small(self, text: str):
        self.parts.append(f"<p class='small'>{text}</p>")

    def bullets(self, items: list[str]):
        self.parts.append("<ul>" + "".join(f"<li>{it}</li>" for it in items) + "</ul>")

    def space(self, h: float = 6):
        self.parts.append(f"<div style='height:{h}pt'></div>")

    def tiles(self, items: list[tuple[str, str, str]], per_row: int = 4):
        cells = "".join(f"<div class='tile'><div class='l'>{l}</div><div class='v'>{v}</div><div class='d'>{d}</div></div>" for l, v, d in items)
        self.parts.append(f"<div class='tiles' style='grid-template-columns:repeat({per_row},1fr)'>{cells}</div>")

    def callout(self, html: str, color=None):
        c = f" style='--c:{color.hexval().replace('0x', '#')}'" if color is not None and hasattr(color, "hexval") else ""
        self.parts.append(f"<div class='call'{c}>{html}</div>")

    def figure(self, path: Path, caption: str, width: float = CONTENT_W):
        self.fig_no += 1
        share = min(100, round(100 * width / CONTENT_W))
        self.parts.append(f"<figure><img style='width:{share}%' src='{Path(path).resolve().as_uri()}'>"
                          f"<figcaption><b>{self.LABELS['figure']} {self.fig_no}.</b> {caption}</figcaption></figure>")

    def table(self, header: list[str], rows: list[list], widths: list[float] | None = None, align_right_from: int = 1):
        cols = ""
        if widths:
            total = sum(widths)
            cols = "<colgroup>" + "".join(f"<col style='width:{w / total:.1%}'>" for w in widths) + "</colgroup>"
        head = "".join(f"<th>{h}</th>" for h in header)
        body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in r) + "</tr>" for r in rows)
        self.parts.append(f"<table>{cols}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")

    def build(self):
        q = lambda t: str(t).replace("\\", "\\\\").replace('"', '\\"')
        css = _CSS.replace("__FOOTER__", q(self.footer)).replace("__TITLE__", q(self.title))
        cover = (f"<div class='cover'><div class='k'>{self.LABELS['kicker']}</div><h1>{self.title}</h1><div class='s'>{self.subtitle}</div>"
                 f"<div class='m'>{'<br>'.join(self.meta)}</div></div>")
        html = (f"<!doctype html><html lang='ar' dir='rtl'><head><meta charset='utf-8'><title>{self.title}</title><style>{css}</style></head>"
                f"<body>{cover}{''.join(self.parts)}</body></html>")
        src = self.path.with_suffix(".html")
        src.write_text(html, encoding="utf-8")
        from sheets import print_pdf
        print_pdf(src, self.path)
        src.unlink(missing_ok=True)
        return self.path


def make_report(lang: str, *args, **kwargs):
    """Report for English, HtmlReport for Arabic."""
    return HtmlReport(*args, **kwargs) if str(lang).lower().startswith("ar") else Report(*args, **kwargs)
