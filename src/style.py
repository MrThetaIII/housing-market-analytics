"""Shared look for the charts, the Streamlit dashboard and the PDF report.

One palette, one Plotly template and a few small helpers, so that the
dashboard and the report draw the same figures from the same code.
The palette is the colour-blind-checked reference set from the dataviz skill
(fixed slot order, never cycled; status colours kept apart from series colours).
"""
from __future__ import annotations

import os
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio

# ---- colours -----------------------------------------------------------------
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = SERIES
INK = "#191919"
INK2 = "#666666"
MUTED = "#b8b8b8"          # de-emphasised marks (context series, "other")
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SURFACE = "#ffffff"
PLANE = "#f7f8fa"
GOOD, WARNING, SERIOUS, CRITICAL = "#0aac23", "#fbb315", "#f18a59", "#dc3c3d"
SEQ_BLUES = ["#eef5fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
DIVERGING = ["#1757ac", "#519ced", "#b6d5f8", "#efefef", "#f6b4b4", "#ec4647", "#b32627"]
FONT = "Segoe UI, system-ui, -apple-system, sans-serif"
FONT_AR = "Segoe UI, Tahoma, Arial, sans-serif"


# ---- language ----------------------------------------------------------------
LANG = os.environ.get("REPORT_LANG", "en")        # "en" or "ar"; charts read it when they are drawn
_RLE, _PDF = "‫", "‬"                     # right-to-left embedding, so mixed Arabic/Latin lines keep their order


def set_lang(lang: str) -> None:
    global LANG
    LANG = "ar" if str(lang).lower().startswith("ar") else "en"


def rtl(text: str) -> str:
    """Mark each line of a chart string as right-to-left (chart text has no CSS direction)."""
    return "<br>".join(f"{_RLE}{part}{_PDF}" if part else part for part in str(text).split("<br>"))


def L(en: str, ar: str) -> str:
    """Pick the English or the Arabic wording of a chart or report string."""
    return rtl(ar) if LANG == "ar" else en


def T(en: str, ar: str) -> str:
    """As L, but plain text (for HTML and the PDF, where the page itself is right-to-left)."""
    return ar if LANG == "ar" else en


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})"


# ---- plotly template ---------------------------------------------------------
def _template() -> go.layout.Template:
    axis = dict(
        gridcolor=GRID, gridwidth=1, linecolor=AXIS, linewidth=1, zeroline=False,
        ticks="", tickfont=dict(color=INK2, size=12), title=dict(font=dict(color=INK2, size=12), standoff=8),
        automargin=True,
    )
    t = go.layout.Template()
    t.layout = go.Layout(
        font=dict(family=FONT, color=INK, size=13),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        colorway=SERIES,
        title=dict(x=0, xref="paper", xanchor="left", y=0.97, yanchor="top",
                   font=dict(size=16, color=INK), pad=dict(l=0, b=8)),
        margin=dict(l=8, r=16, t=34, b=8),
        xaxis=dict(axis, showgrid=False), yaxis=dict(axis),
        legend=dict(orientation="h", x=0, xanchor="left", y=1.0, yanchor="bottom",
                    font=dict(color=INK2, size=12), bgcolor="rgba(0,0,0,0)", title=dict(text="")),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=GRID, font=dict(family=FONT, color=INK, size=12)),
        hovermode="closest",
        bargap=0.45, bargroupgap=0.08,
        colorscale=dict(sequential=[[i / 7, c] for i, c in enumerate(SEQ_BLUES)],
                        diverging=[[i / 6, c] for i, c in enumerate(DIVERGING)]),
        coloraxis=dict(colorbar=dict(thickness=10, outlinewidth=0, tickfont=dict(color=INK2, size=11),
                                     title=dict(font=dict(color=INK2, size=11)))),
    )
    t.data.bar = [go.Bar(marker=dict(cornerradius=4, line=dict(width=0)))]
    t.data.scatter = [go.Scatter(line=dict(width=2), marker=dict(size=8, line=dict(width=2, color=SURFACE)))]
    t.data.histogram = [go.Histogram(marker=dict(line=dict(width=1, color=SURFACE)))]
    t.data.heatmap = [go.Heatmap(xgap=2, ygap=2, colorbar=dict(thickness=10, outlinewidth=0))]
    return t


pio.templates["portfolio"] = _template()
pio.templates.default = "portfolio"


def titled(fig: go.Figure, title: str, subtitle: str = "", height: int = 380) -> go.Figure:
    """Attach an insight title and a quieter subtitle.

    They are kept as metadata: the dashboard prints them as wrapping HTML above
    the chart, and the exporter writes them into the image.
    """
    fig.update_layout(meta=dict(title=title, subtitle=subtitle), height=height)
    fig.update_traces(cliponaxis=False, selector=dict(type="bar"))      # value labels at bar ends are never cut off
    return fig


def band(fig: go.Figure, x, lo, hi, color: str, name: str = "80% range", row=None, col=None) -> None:
    """Shaded interval behind a line (a wash, never a block)."""
    kw = dict(row=row, col=col) if row else {}
    fig.add_trace(go.Scatter(x=x, y=hi, mode="lines", line=dict(width=0), hoverinfo="skip",
                             showlegend=False), **kw)
    fig.add_trace(go.Scatter(x=x, y=lo, mode="lines", line=dict(width=0), fill="tonexty",
                             fillcolor=rgba(color, 0.16), name=name, hoverinfo="skip"), **kw)


# ---- numbers -----------------------------------------------------------------
def compact(v: float, prefix: str = "", digits: int = 1) -> str:
    """1,284 / 12.9K / 4.2M with an optional currency prefix."""
    if v is None or v != v:
        return "n/a"
    sign = "-" if v < 0 else ""
    a = abs(v)
    for limit, div, suffix in ((1e9, 1e9, "B"), (1e6, 1e6, "M"), (1e4, 1e3, "K")):
        if a >= limit:
            return f"{sign}{prefix}{a / div:.{digits}f}{suffix}"
    return f"{sign}{prefix}{a:,.0f}"


def pct(v: float, digits: int = 1, signed: bool = False) -> str:
    if v is None or v != v:
        return "n/a"
    return f"{v * 100:+.{digits}f}%" if signed else f"{v * 100:.{digits}f}%"


def pvalue(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


# ---- static export (for the PDF and the showcase images) ---------------------
_BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    str(Path.home() / r"AppData\Local\BraveSoftware\Brave-Browser\Application\brave.exe"),
    r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
]


def export_figures(figs: dict[str, go.Figure], outdir: Path, width: int = 860, scale: float = 2.5) -> dict[str, Path]:
    """Write every figure to PNG in one browser session. Returns name -> path."""
    import textwrap
    outdir.mkdir(parents=True, exist_ok=True)
    names = list(figs)
    paths = [outdir / f"{n}.png" for n in names]
    prepared = []
    ar = LANG == "ar"
    plain = lambda t: str(t).replace(_RLE, "").replace(_PDF, "")
    for n in names:
        f = go.Figure(figs[n])
        meta = f.layout.meta or {}
        t_lines = textwrap.wrap(plain(meta.get("title", "")), int((width - 48) / (9.2 if ar else 8.4))) or [""]
        s_lines = textwrap.wrap(plain(meta.get("subtitle", "")), int((width - 48) / (6.4 if ar else 5.9)))
        if ar:
            t_lines, s_lines = [rtl(x) for x in t_lines], [rtl(x) for x in s_lines]
        text = "<b>" + "<br>".join(t_lines) + "</b>"
        if s_lines:
            text += f"<br><span style='font-size:12px;color:{INK2}'>" + "<br>".join(s_lines) + "</span>"
        head = 22 * len(t_lines) + 17 * len(s_lines) + 18
        top = (f.layout.margin.t or 34) + head
        side = dict(x=1 - 24 / width, xanchor="right") if ar else dict(x=24 / width, xanchor="left")
        f.update_layout(width=width, height=(f.layout.height or 420) + head, title_text=text,
                        title=dict(xref="container", y=1, yref="container", yanchor="top", pad=dict(t=16, l=0, r=0), **side),
                        margin=dict(l=24, r=max(28, f.layout.margin.r or 0), t=top, b=24))
        if ar:
            f.update_layout(font=dict(family=FONT_AR), title_font_family=FONT_AR)
        prepared.append(f)

    def run() -> None:
        pio.write_images(fig=prepared, file=[str(p) for p in paths], scale=scale)

    try:
        run()
    except Exception:
        # Kaleido could not start the default browser: point it at another Chromium.
        for b in _BROWSERS:
            if Path(b).exists():
                os.environ["BROWSER_PATH"] = b
                run()
                break
        else:
            raise
    return dict(zip(names, paths))


# ---- streamlit helpers -------------------------------------------------------
CSS = f"""
<style>
html, body, [class*="css"], .stMarkdown, .stMetric {{ font-family: {FONT}; }}
.stApp {{ background: {PLANE}; }}
.block-container {{ padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1280px; }}
#MainMenu, footer {{ visibility: hidden; }}
.hero {{ background: linear-gradient(120deg, #0e3d7e 0%, #257de0 62%, #00b894 130%); color: #fff;
        border-radius: 18px; padding: 26px 30px; margin-bottom: 18px; }}
.hero h1 {{ color: #fff; font-size: 30px; font-weight: 650; margin: 0 0 6px 0; padding: 0; letter-spacing: -0.3px; }}
.hero p {{ color: rgba(255,255,255,0.88); font-size: 15px; margin: 0; max-width: 860px; line-height: 1.5; }}
.hero .chips {{ margin-top: 14px; }}
.hero .chip {{ display: inline-block; background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.22);
        border-radius: 999px; padding: 3px 12px; font-size: 12px; margin-right: 6px; }}
.kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 4px 0 18px 0; }}
.kpi {{ background: {SURFACE}; border: 1px solid rgba(11,11,11,0.08); border-radius: 14px; padding: 14px 16px; }}
.kpi .l {{ color: {INK2}; font-size: 12.5px; }}
.kpi .v {{ color: {INK}; font-size: 26px; font-weight: 650; line-height: 1.25; letter-spacing: -0.3px; }}
.kpi .d {{ color: {INK2}; font-size: 12px; }}
.kpi .d.up {{ color: #006c10; }} .kpi .d.down {{ color: #b32627; }}
.note {{ background: {SURFACE}; border: 1px solid rgba(11,11,11,0.08); border-left: 4px solid {BLUE};
        border-radius: 10px; padding: 12px 16px; margin: 6px 0 14px 0; color: {INK}; font-size: 14.5px; line-height: 1.55; }}
.note.warn {{ border-left-color: {WARNING}; }} .note.good {{ border-left-color: {GOOD}; }}
.note b {{ font-weight: 650; }}
h2, h3 {{ letter-spacing: -0.2px; }}
div[data-testid="stVerticalBlockBorderWrapper"] {{ background: {SURFACE}; border-radius: 14px;
        border-color: rgba(11,11,11,0.08) !important; }}
.ct {{ color: {INK}; font-size: 16px; font-weight: 650; line-height: 1.35; letter-spacing: -0.1px; }}
.cs {{ color: {INK2}; font-size: 12.5px; line-height: 1.45; margin-top: 3px; }}
div[data-testid="stDataFrame"] {{ border-radius: 12px; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 4px; }}
.stTabs [data-baseweb="tab"] {{ border-radius: 10px 10px 0 0; padding: 8px 16px; font-weight: 600; }}
.foot {{ color: {INK2}; font-size: 12px; margin-top: 26px; border-top: 1px solid {GRID}; padding-top: 10px; }}
</style>
"""


def hero(st, title: str, text: str, chips: list[str]) -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    chip_html = "".join(f"<span class='chip'>{c}</span>" for c in chips)
    st.markdown(f"<div class='hero'><h1>{title}</h1><p>{text}</p><div class='chips'>{chip_html}</div></div>",
                unsafe_allow_html=True)


def kpis(st, items: list[tuple]) -> None:
    """items: (label, value, detail[, 'up'|'down'|''])."""
    cells = []
    for it in items:
        label, value, detail = it[0], it[1], it[2] if len(it) > 2 else ""
        tone = it[3] if len(it) > 3 else ""
        arrow = {"up": "&#9650; ", "down": "&#9660; "}.get(tone, "")
        cells.append(f"<div class='kpi'><div class='l'>{label}</div><div class='v'>{value}</div>"
                     f"<div class='d {tone}'>{arrow}{detail}</div></div>")
    st.markdown(f"<div class='kpis'>{''.join(cells)}</div>", unsafe_allow_html=True)


def note(st, html: str, kind: str = "") -> None:
    st.markdown(f"<div class='note {kind}'>{html}</div>", unsafe_allow_html=True)


def show(st, fig: go.Figure, key: str | None = None) -> None:
    meta = fig.layout.meta or {}
    with st.container(border=True):
        if meta.get("title"):
            sub = f"<div class='cs'>{meta['subtitle']}</div>" if meta.get("subtitle") else ""
            st.markdown(f"<div class='ct'>{meta['title']}</div>{sub}", unsafe_allow_html=True)
        st.plotly_chart(fig, width="stretch", key=key,
                        config={"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]})


def footer(st, text: str) -> None:
    st.markdown(f"<div class='foot'>{text}</div>", unsafe_allow_html=True)
