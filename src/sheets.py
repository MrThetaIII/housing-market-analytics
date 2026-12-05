"""Showcase sheets: 16:9 presentation images that combine a pipeline, stat tiles,
several charts and short notes on one page, in English or Arabic.

A sheet is an HTML page (so Arabic is shaped and laid out right-to-left by the
browser) with Plotly charts placed in it as images. The page is photographed at
2400x1350 by the same installed Chromium browser that draws the charts.

    s = Sheet("Title that states the finding", "One quieter line of context.")
    s.add(tiles([("19.1M", "net revenue"), ...]))
    s.add(row(panel(fig_a, "Panel label", note="what to see"), panel(fig_b, "..."), widths=[3, 2]))
    render([s, ...], outdir, names=["01_at_a_glance", ...], footer="Project · data · period")

Sizes in this file are CSS pixels on a 1600x900 page.
"""
from __future__ import annotations

import asyncio
import base64
import html as _html
import os
import tempfile
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio

import style
from style import BLUE, INK, INK2

W, H = 1600, 900
BG, CARD, LINE, GREY = "#fbfaf7", "#ffffff", "#e3e1da", "#8b8b8b"
PALE = {"blue": "#dbe8f8", "orange": "#fbe3d8", "aqua": "#d5f1ea", "yellow": "#fdefc8", "violet": "#e4defa", "grey": "#eeede8"}
TEXT = {"blue": "#1757ac", "orange": "#b8501c", "aqua": "#00735c", "yellow": "#8a5d00", "violet": "#4a35a8", "grey": "#555555"}

esc = _html.escape


def ar() -> bool:
    return style.LANG == "ar"


class _Chart:
    """A chart waiting to be drawn; replaced by an <img> when the sheet is rendered."""

    def __init__(self, fig: go.Figure, height: int):
        self.fig, self.height = fig, height


class Sheet:
    def __init__(self, title: str, subtitle: str = ""):
        self.title, self.subtitle = title, subtitle
        self.blocks: list = []

    def add(self, *blocks) -> "Sheet":
        self.blocks += list(blocks)
        return self


# ---- building blocks (each returns a nested list of HTML strings and charts) ----
def tiles(items: list[tuple], accent: tuple[int, ...] = (0,)) -> list:
    """Row of big numbers. items: (value, label[, detail]). `accent` = indexes drawn in blue."""
    cells = []
    for i, it in enumerate(items):
        detail = f"<div class='td'>{it[2]}</div>" if len(it) > 2 and it[2] else ""
        cells.append(f"<div class='tile'><div class='tv{' acc' if i in accent else ''}'>{it[0]}</div><div class='tl'>{it[1]}</div>{detail}</div>")
    return [f"<div class='tiles' style='grid-template-columns:repeat({len(items)},1fr)'>{''.join(cells)}</div>"]


def pipeline(steps: list[tuple], label: str = "", legend: list[tuple] | None = None) -> list:
    """Row of boxes joined by arrows. steps: (name, detail[, colour key from PALE])."""
    arrow = "&#8592;" if ar() else "&#8594;"
    cells = []
    for i, st in enumerate(steps):
        colour = st[2] if len(st) > 2 else "blue"
        cells.append(f"<div class='step' style='background:{PALE[colour]}'><b>{st[0]}</b><span>{st[1]}</span></div>")
        if i < len(steps) - 1:
            cells.append(f"<div class='arrow'>{arrow}</div>")
    head = f"<div class='label'>{label}</div>" if label else ""
    leg = ""
    if legend:
        leg = "<div class='pleg'>" + "".join(f"<span style='color:{TEXT[c]}'>&#9632; {t}</span>" for t, c in legend) + "</div>"
    return [f"<div class='pipe-wrap'>{head}<div class='pipe'>{''.join(cells)}</div>{leg}</div>"]


def card(label: str, items: list[str] | None = None, text: str = "", tone: str = "") -> list:
    """Box with a small heading and bullets or a paragraph. tone: '', 'good', 'warn', 'blue'."""
    body = f"<p>{text}</p>" if text else ""
    if items:
        body += "<ul>" + "".join(f"<li>{it}</li>" for it in items) + "</ul>"
    return [f"<div class='card {tone}'><div class='label'>{label}</div>{body}</div>"]


def stat(value: str, label: str, tone: str = "") -> list:
    """One big number with a line under it, for use beside a chart."""
    return [f"<div class='stat {tone}'><div class='sv'>{value}</div><div class='sl'>{label}</div></div>"]


def panel(fig: go.Figure, label: str = "", note: str = "", height: int = 300) -> list:
    """A chart with a short heading and an optional one-line reading note."""
    head = f"<div class='ph'>{label}</div>" if label else ""
    foot = f"<div class='pn'>{note}</div>" if note else ""
    return [f"<div class='panel'>{head}", _Chart(fig, height), f"{foot}</div>"]


def row(*cells, widths: list[float] | None = None, gap: int = 28) -> list:
    """Place blocks side by side. widths are relative (default: equal)."""
    widths = widths or [1] * len(cells)
    cols = " ".join(f"minmax(0,{w}fr)" for w in widths)
    out: list = [f"<div class='row' data-widths='{','.join(str(w) for w in widths)}' style='grid-template-columns:{cols};gap:{gap}px'>"]
    for c, w in zip(cells, widths):
        out.append(f"<div class='cell' data-w='{w}'>")
        out += c if isinstance(c, list) else [c]
        out.append("</div>")
    out.append("</div>")
    return out


def stack(*blocks, gap: int = 16) -> list:
    """Place blocks one above the other inside a row cell."""
    out: list = [f"<div class='stack' style='gap:{gap}px'>"]
    for b in blocks:
        out += b if isinstance(b, list) else [b]
    out.append("</div>")
    return out


def text(html: str, cls: str = "") -> list:
    return [f"<div class='text {cls}'>{html}</div>"]


# ---- rendering -----------------------------------------------------------------
_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1600px; height: 900px; overflow: hidden; background: #fbfaf7; }
body { font-family: "Segoe UI", Tahoma, Arial, sans-serif; color: #191919; }
.page { position: absolute; inset: 0; padding: 34px 64px 44px; display: flex; flex-direction: column; }
.bar { width: 74px; height: 7px; background: #257de0; margin-bottom: 16px; }
h1 { font-size: 37px; line-height: 1.22; font-weight: 700; letter-spacing: -0.4px; }
[dir=rtl] h1 { font-size: 35px; line-height: 1.5; letter-spacing: 0; }
.sub { font-size: 19.5px; color: #666; margin-top: 6px; line-height: 1.45; }
.body { flex: 1; min-height: 0; display: flex; flex-direction: column; gap: 20px; margin-top: 22px; overflow: hidden; }
.foot { height: 26px; border-top: 1.5px solid #e3e1da; margin-top: 12px; padding-top: 9px; display: flex; justify-content: space-between; font-size: 13px; color: #8b8b8b; }
.label { font-size: 14px; font-weight: 700; color: #8b8b8b; letter-spacing: 0.6px; text-transform: uppercase; margin-bottom: 10px; }
[dir=rtl] .label { letter-spacing: 0; font-size: 15.5px; }
.tiles { display: grid; gap: 18px; }
.tile { background: #fff; border: 1.5px solid #e3e1da; border-radius: 14px; padding: 16px 14px 15px; text-align: center; }
.tv { font-size: 38px; font-weight: 700; line-height: 1.2; direction: ltr; white-space: nowrap; }
.tv.acc { color: #257de0; }
.tl { font-size: 16px; color: #555; margin-top: 5px; line-height: 1.35; }
.td { font-size: 13px; color: #8b8b8b; margin-top: 3px; line-height: 1.35; }
.pipe { display: flex; align-items: stretch; gap: 6px; }
.step { flex: 1; border-radius: 12px; padding: 13px 10px 14px; text-align: center; display: flex; flex-direction: column; justify-content: center; gap: 5px; min-height: 92px; }
.step b { font-size: 17px; font-weight: 700; line-height: 1.3; }
.step span { font-size: 14.5px; color: #333; line-height: 1.35; }
.arrow { align-self: center; color: #8b8b8b; font-size: 22px; flex: 0 0 22px; text-align: center; }
.pleg { display: flex; gap: 26px; font-size: 14px; margin-top: 8px; }
.card { background: #fff; border: 1.5px solid #e3e1da; border-radius: 14px; padding: 18px 22px 16px; height: 100%; }
.card.good { border-inline-start: 6px solid #0aac23; } .card.warn { border-inline-start: 6px solid #fbb315; } .card.blue { border-inline-start: 6px solid #257de0; }
.card p { font-size: 17px; line-height: 1.55; }
.card ul { list-style: none; }
.card li { font-size: 17px; line-height: 1.45; padding-inline-start: 22px; position: relative; margin-bottom: 9px; }
.card li::before { content: ""; position: absolute; inset-inline-start: 0; top: 0.5em; width: 9px; height: 9px; background: #257de0; }
.stat { background: #fff; border: 1.5px solid #e3e1da; border-radius: 14px; padding: 14px 18px; }
.stat.good { border-inline-start: 6px solid #0aac23; } .stat.warn { border-inline-start: 6px solid #fbb315; } .stat.blue { border-inline-start: 6px solid #257de0; }
.sv { font-size: 34px; font-weight: 700; line-height: 1.2; direction: ltr; text-align: start; unicode-bidi: plaintext; }
[dir=rtl] .sv { text-align: right; }
.sl { font-size: 15.5px; color: #555; line-height: 1.4; margin-top: 4px; }
.row { display: grid; align-items: stretch; flex: 1; min-height: 0; }
.row.fixed { flex: 0 0 auto; }
.cell { min-width: 0; min-height: 0; display: flex; flex-direction: column; }
.stack { display: flex; flex-direction: column; height: 100%; }
.panel { display: flex; flex-direction: column; min-width: 0; }
.ph { font-size: 18.5px; font-weight: 700; margin-bottom: 4px; line-height: 1.35; }
.pn { font-size: 14.5px; color: #666; margin-top: 2px; line-height: 1.4; }
.panel img { display: block; width: 100%; }
.text { font-size: 17px; line-height: 1.55; } .text.big { font-size: 21px; } .text.muted { color: #666; }
b { font-weight: 700; }
.ltr { direction: ltr; unicode-bidi: isolate; display: inline-block; }
"""

_BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    str(Path.home() / r"AppData\Local\BraveSoftware\Brave-Browser\Application\brave.exe"),
    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def browser_path() -> str | None:
    if os.environ.get("BROWSER_PATH") and Path(os.environ["BROWSER_PATH"]).exists():
        return os.environ["BROWSER_PATH"]
    return next((b for b in _BROWSERS if Path(b).exists()), None)


def _flatten(blocks) -> list:
    out = []
    for b in blocks:
        out += _flatten(b) if isinstance(b, list) else [b]
    return out


def _layout(parts: list) -> dict[int, float]:
    """Chart index -> available width, by walking the row/cell structure."""
    widths: dict[int, float] = {}
    stack_: list[dict] = []
    current = float(W - 128)
    depth_marks: list[tuple[str, float]] = []      # (kind, width to restore)
    for i, p in enumerate(parts):
        if isinstance(p, _Chart):
            widths[i] = current
            continue
        for token in _tokens(p):
            if token.startswith("<div class='row'"):
                ws = [float(x) for x in token.split("data-widths='")[1].split("'")[0].split(",")]
                gap = float(token.split("gap:")[1].split("px")[0])
                stack_.append(dict(outer=current, ws=ws, gap=gap))
                depth_marks.append(("row", current))
            elif token.startswith("<div class='cell'"):
                r = stack_[-1]
                w = float(token.split("data-w='")[1].split("'")[0])
                depth_marks.append(("cell", current))
                current = (r["outer"] - r["gap"] * (len(r["ws"]) - 1)) * w / sum(r["ws"])
            elif token.startswith("<div"):
                depth_marks.append(("div", current))
            elif token == "</div>":
                kind, restore = depth_marks.pop()
                current = restore
                if kind == "row":
                    stack_.pop()
    return widths


def _tokens(html: str) -> list[str]:
    """Opening and closing div tags of an HTML string, in order."""
    import re
    return re.findall(r"<div[^>]*>|</div>", html)


def render(sheets: list[Sheet], outdir: Path, names: list[str], footer: str, scale: float = 1.5) -> list[Path]:
    """Draw every chart, lay out every sheet and write one PNG per sheet. Prints CHECK when a sheet overflows."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    rtl_ = ar()
    tmp = Path(tempfile.mkdtemp(prefix="sheets_"))
    pages, charts = [], []
    for si, s in enumerate(sheets):
        parts = _flatten(s.blocks)
        widths = _layout(parts)
        html_parts = []
        for i, p in enumerate(parts):
            if isinstance(p, _Chart):
                w = int(widths[i])
                f = go.Figure(p.fig)
                f.update_layout(width=w, height=p.height, title_text="", margin=dict(l=6, r=14, t=f.layout.margin.t if f.layout.margin.t and f.layout.margin.t < 34 else 26, b=6),
                                paper_bgcolor=BG, plot_bgcolor=BG, font=dict(family=style.FONT_AR if rtl_ else style.FONT, size=14))
                f.update_xaxes(tickfont_size=13.5, title_font_size=14)
                f.update_yaxes(tickfont_size=13.5, title_font_size=14)
                f.update_layout(legend_font_size=14)
                f.update_annotations(font_size=13.5)
                path = tmp / f"s{si:02d}_c{i:03d}.png"
                charts.append((f, path))
                html_parts.append(f"<img src='{path.as_uri()}' style='height:{p.height}px'>")
            else:
                html_parts.append(p)
        body = "".join(html_parts)
        pages.append(
            f"<!doctype html><html lang='{'ar' if rtl_ else 'en'}' dir='{'rtl' if rtl_ else 'ltr'}'><head><meta charset='utf-8'><style>{_CSS}</style></head><body>"
            f"<div class='page'><div class='bar'></div><h1>{s.title}</h1><div class='sub'>{s.subtitle}</div>"
            f"<div class='body'>{body}</div>"
            f"<div class='foot'><span>{footer}</span><span class='ltr'>{si + 1:02d} / {len(sheets):02d}</span></div></div></body></html>")

    if charts:
        def draw() -> None:
            pio.write_images(fig=[c[0] for c in charts], file=[str(c[1]) for c in charts], scale=2)
        try:
            draw()
        except Exception:
            b = browser_path()
            if not b:
                raise
            os.environ["BROWSER_PATH"] = b
            draw()

    out_paths = [outdir / f"{n}.png" for n in names]
    asyncio.run(_shoot(pages, out_paths, tmp, scale))
    return out_paths


_CHECK_JS = """(() => { const out = []; const b = document.querySelector('.body');
if (b.scrollHeight > b.clientHeight + 2) out.push('content is ' + (b.scrollHeight - b.clientHeight) + 'px taller than the sheet');
for (const el of document.querySelectorAll('.body *')) { if (el.scrollWidth > el.clientWidth + 3 && !['IMG'].includes(el.tagName)) out.push('text wider than its box: ' + el.textContent.trim().slice(0, 30)); }
const h = document.querySelector('h1'); if (h.getBoundingClientRect().height > 110) out.push('title takes more than two lines');
return [...new Set(out)].join(' | '); })()"""


async def _shoot(pages: list[str], out_paths: list[Path], tmp: Path, scale: float) -> None:
    import choreographer
    async with choreographer.Browser(path=browser_path(), headless=True) as browser:
        for i, (page, out) in enumerate(zip(pages, out_paths)):
            src = tmp / f"sheet_{i:02d}.html"
            src.write_text(page, encoding="utf-8")
            tab = await browser.create_tab(src.as_uri())
            await tab.send_command("Emulation.setDeviceMetricsOverride", params=dict(width=W, height=H, deviceScaleFactor=scale, mobile=False))
            await asyncio.sleep(0.9)
            check = await tab.send_command("Runtime.evaluate", params=dict(expression=_CHECK_JS, returnByValue=True))
            problems = check.get("result", {}).get("result", {}).get("value", "")
            shot = await tab.send_command("Page.captureScreenshot", params=dict(format="png", clip=dict(x=0, y=0, width=W, height=H, scale=1)))
            out.write_bytes(base64.b64decode(shot["result"]["data"]))
            print(("CHECK " if problems else "ok    ") + out.name + (f"  <- {problems}" if problems else ""))
            await browser.close_tab(tab)


async def _print_pdf(html_path: Path, pdf_path: Path) -> None:
    import choreographer
    async with choreographer.Browser(path=browser_path(), headless=True) as browser:
        tab = await browser.create_tab(Path(html_path).resolve().as_uri())
        await asyncio.sleep(2.5)
        r = await tab.send_command("Page.printToPDF", params=dict(printBackground=True, preferCSSPageSize=True, displayHeaderFooter=False))
        Path(pdf_path).write_bytes(base64.b64decode(r["result"]["data"]))


def print_pdf(html_path: Path, pdf_path: Path) -> Path:
    """Print an HTML file to PDF with the installed Chromium browser."""
    asyncio.run(_print_pdf(Path(html_path), Path(pdf_path)))
    return Path(pdf_path)
