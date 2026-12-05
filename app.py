"""Streamlit dashboard for the housing market study.

Run:  python -m streamlit run app.py

Every tab has its own controls. On a phone the page stacks into one column, legends move
above the charts and long labels are shortened (add ?view=phone to the address to force it).
"""
from __future__ import annotations

import json
import re
import sys
import textwrap
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
import charts  # noqa: E402
from style import (AQUA, AXIS, BLUE, INK, INK2, ORANGE, RED, SEQ_BLUES, SERIES, SURFACE,  # noqa: E402
                   compact, footer, hero, kpis, note, pct, rgba, titled)

st.set_page_config(page_title="Housing Market Analytics", page_icon=":house:", layout="wide")
P = ROOT / "data" / "processed"


@st.cache_data
def load() -> dict:
    names = ["us", "us_forecast_path", "states", "metros", "metro_history", "forecast_scores", "forecast_by_era", "us_backtest",
             "forecast_next", "yoy_distribution", "market_now", "ames_scored", "fireplace_groups", "fireplace_balance", "fireplace_estimates"]
    d = {n: pd.read_parquet(P / f"{n}.parquet") for n in names}
    d["res"] = json.loads((ROOT / "outputs" / "results.json").read_text(encoding="utf-8"))
    # distance of every metro from the pack, every month (the same robust z-score the analysis uses)
    h = d["metro_history"].dropna(subset=["yoy"])[["date", "metro", "yoy"]].copy()
    med = h.groupby("date").yoy.transform("median")
    mad = (h.yoy - med).abs().groupby(h.date).transform("median")
    h["z"] = (h.yoy - med) / (1.4826 * mad)
    d["market_z"] = h
    return d


def is_phone() -> bool:
    try:
        if st.query_params.get("view") == "phone":
            return True
        return "Mobi" in (st.context.headers.get("User-Agent") or "")
    except Exception:
        return False


D = load()
R = D["res"]
mk, fc, ma, sa, fp, am = (R[k] for k in ("market", "forecast", "market_anomalies", "sale_anomalies", "fireplace", "ames"))
best = fc["best_model"]
m, us, hist, nxt = D["metros"], D["us"], D["metro_history"], D["forecast_next"]
PHONE = is_phone()
as_of = pd.Timestamp(R["as_of"])

EXTRA_CSS = f"""
<style>
.stAppDeployButton {{ display: none; }}
header[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 3.6rem; }}
[class*="st-key-card_"] {{ background: {SURFACE}; border-radius: 14px; border-color: rgba(11,11,11,0.08) !important; }}
.lg {{ display: flex; flex-wrap: wrap; gap: 3px 14px; margin: 8px 0 0; font-size: 12px; color: {INK2}; line-height: 1.4; }}
.lg span {{ display: inline-flex; align-items: center; gap: 6px; }}
.lg i {{ width: 11px; height: 11px; border-radius: 3px; display: inline-block; flex: 0 0 auto; }}
.sec {{ font-size: 19px; font-weight: 650; letter-spacing: -0.2px; margin: 18px 0 2px; color: {INK}; }}
.secs {{ color: {INK2}; font-size: 13.5px; margin: 0 0 10px; line-height: 1.5; }}
.method {{ font-size: 14px; line-height: 1.6; color: {INK}; }}
.method b {{ font-weight: 650; }}
.method p {{ margin: 0 0 10px; }}
@media (max-width: 640px) {{
  .block-container {{ padding: 3.4rem 0.8rem 2rem; }}
  .hero {{ padding: 18px 16px; border-radius: 14px; }}
  .hero h1 {{ font-size: 23px; }}
  .hero p {{ font-size: 13.5px; }}
  .hero .chip {{ margin-bottom: 5px; font-size: 11px; padding: 2px 9px; }}
  .kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }}
  .kpis .kpi:last-child:nth-child(odd) {{ grid-column: span 2; }}
  .kpi {{ padding: 10px 12px; }}
  .kpi .v {{ font-size: 20px; }}
  .kpi .l, .kpi .d {{ font-size: 11.5px; }}
  .note {{ font-size: 13.5px; padding: 10px 12px; }}
  .ct {{ font-size: 14.5px; }}
  .sec {{ font-size: 17px; }}
  .stTabs [data-baseweb="tab"] {{ padding: 6px 10px; font-size: 13px; }}
}}
</style>
"""


# ---- page helpers ------------------------------------------------------------------------------
def section(title: str, text: str = "") -> None:
    st.markdown(f"<div class='sec'>{title}</div>" + (f"<div class='secs'>{text}</div>" if text else ""), unsafe_allow_html=True)


def retitle(fig: go.Figure, title: str | None = None, subtitle: str | None = None, height: int | None = None) -> go.Figure:
    meta = dict(fig.layout.meta or {})
    if title is not None:
        meta["title"] = title
    if subtitle is not None:
        meta["subtitle"] = subtitle
    fig.update_layout(meta=meta)
    if height:
        fig.update_layout(height=height)
    return fig


def _short(label: str) -> str:
    """A label that fits beside a chart on a phone: 'Austin, TX' -> 'Austin'; long text wraps."""
    if re.search(r", [A-Z]{2}$", label):
        label = label[:-4]
    return "<br>".join(textwrap.wrap(label, 17)) or label


def _legend_html(fig: go.Figure) -> str:
    if fig.layout.showlegend is False:
        return ""
    items = []
    for t in fig.data:
        if t.showlegend is False or not t.name:
            continue
        color = None
        if getattr(t, "fill", None) and getattr(t, "fillcolor", None):
            color = t.fillcolor
        elif getattr(t, "mode", None) and "lines" in t.mode and t.line.color:
            color = t.line.color
        elif isinstance(getattr(t.marker, "color", None), str):
            color = t.marker.color
        elif getattr(t, "line", None) is not None and t.line.color:
            color = t.line.color
        items.append(f"<span><i style='background:{color or INK2}'></i>{t.name}</span>")
    return f"<div class='lg'>{''.join(items)}</div>" if len(items) > 1 else ""


def show(fig: go.Figure, key: str) -> None:
    """A chart in a card: wrapping title above it, and a layout that also works on a phone."""
    fig = go.Figure(fig)
    meta = fig.layout.meta or {}
    with st.container(border=True, key=f"card_{key}"):
        html = ""
        if meta.get("title"):
            sub = f"<div class='cs'>{meta['subtitle']}</div>" if meta.get("subtitle") else ""
            html = f"<div class='ct'>{meta['title']}</div>{sub}"
        if PHONE:
            html += _legend_html(fig)                                  # an HTML legend wraps; a Plotly one would run off the side
            cats = [v for t in fig.data if t.type in ("bar", "scatter") and t.y is not None for v in t.y if isinstance(v, str)]
            cats = list(dict.fromkeys(cats))
            if cats:
                fig.update_yaxes(tickmode="array", tickvals=cats, ticktext=[_short(c) for c in cats], tickfont=dict(size=10.5))
            fig.update_layout(showlegend=False, margin=dict(l=2, r=10, t=22, b=4))
            fig.update_xaxes(nticks=6, tickfont=dict(size=10.5), title_font=dict(size=11), tickangle=0)
            if fig.layout.xaxis.dtick == 2:
                fig.update_xaxes(dtick=6)
            xcats = list(dict.fromkeys(v for t in fig.data if t.type == "bar" and t.x is not None for v in t.x if isinstance(v, str)))
            if xcats:
                fig.update_xaxes(tickmode="array", tickvals=xcats, ticktext=["<br>".join(textwrap.wrap(c, 13)) for c in xcats])
            fig.update_yaxes(title_font=dict(size=11), ticklabelstandoff=5)
            fig.update_traces(textfont_size=10, selector=dict(type="bar"))
            if any(t.type == "choropleth" for t in fig.data):
                fig.update_traces(colorbar=dict(orientation="h", y=0, yanchor="top", x=0.5, xanchor="center", len=0.9, thickness=8, title=dict(side="top")))
                fig.update_layout(height=250, margin=dict(l=0, r=0, t=0, b=60), geo=dict(domain=dict(x=[0, 1], y=[0, 1])))
        if html:
            st.markdown(html, unsafe_allow_html=True)
        st.plotly_chart(fig, width="stretch", key=key, theme=None,
                        config={"displaylogo": False, "displayModeBar": False if PHONE else "hover", "modeBarButtonsToRemove": ["lasso2d", "select2d"]})


# ---- charts made for the dashboard controls -----------------------------------------------------
def map_chart(states: pd.DataFrame, col: str) -> go.Figure:
    s = states.dropna(subset=["code"])
    v = s[col]
    hi, lo = s.loc[v.idxmax()], s.loc[v.idxmin()]
    if col == "value":
        scale, zmin, zmax, fmt, bar_title, tick = SEQ_BLUES, float(v.min()), float(v.max()), "$%{z:,.0f}", "Typical home value", dict(tickprefix="$", tickformat="~s")
        title = f"A typical home costs {compact(hi.value, '$')} in {hi.state} and {compact(lo.value, '$')} in {lo.state}"
        sub = "Typical home value by state, middle price tier."
    elif col == "since_2019":
        lim = float(v.abs().max())
        scale, zmin, zmax, fmt, bar_title, tick = (SEQ_BLUES, 0.0, lim, "%{z:+.0%}", "Since end of 2019", dict(tickformat="+.0%")) if v.min() >= 0 else \
                                                  (charts.DIV, -lim, lim, "%{z:+.0%}", "Since end of 2019", dict(tickformat="+.0%"))
        title = f"Every state is above its end-2019 level; {hi.state} leads with {hi[col]:+.0%}" if v.min() >= 0 else \
                f"{int((v < 0).sum())} states are below their end-2019 level; {hi.state} leads with {hi[col]:+.0%}"
        sub = f"Change in typical home value since December 2019. Smallest rise: {lo.state} ({lo[col]:+.0%})."
    else:
        lim = float(v.abs().max())
        scale, zmin, zmax, fmt, bar_title, tick = charts.DIV, -lim, lim, "%{z:+.1%}", "1-year change", dict(tickformat="+.0%")
        title = f"Values are rising in the Northeast and Midwest and falling in {int((v < 0).sum())} states, mostly in the South and West"
        sub = f"One-year change in typical home value by state. Strongest: {hi.state} ({hi[col]:+.1%}). Weakest: {lo.state} ({lo[col]:+.1%})."
    fig = go.Figure(go.Choropleth(locations=s.code, z=v, locationmode="USA-states", colorscale=scale if isinstance(scale[0], list) else [[i / (len(scale) - 1), c] for i, c in enumerate(scale)],
                                  zmin=zmin, zmax=zmax, marker_line_color=SURFACE, marker_line_width=1.2, customdata=np.stack([s.state, s.value], axis=1),
                                  colorbar=dict(title=bar_title, thickness=10, len=0.7, outlinewidth=0, **tick),
                                  hovertemplate="<b>%{customdata[0]}</b><br>" + fmt + "<br>typical home $%{customdata[1]:,.0f}<extra></extra>"))
    fig.update_geos(scope="usa", bgcolor="rgba(0,0,0,0)", lakecolor=SURFACE, showlakes=False)
    fig.update_layout(margin=dict(l=0, r=0, t=6, b=0), geo=dict(projection_type="albers usa", domain=dict(x=[0, 1], y=[0, 1])))
    return titled(fig, title, sub, 330)


RANKS = {"1-year change": ("yoy", "than a year ago", "1-year change in typical home value"),
         "Change since mid-2022": ("since", "than in June 2022", "Change in typical home value since June 2022"),
         "Pandemic boom, end-2019 to mid-2022": ("boom", "than at the end of 2019", "Rise from December 2019 to June 2022"),
         "Change since 2000": ("since_2000", "than in 2000", "Change in typical home value since 2000")}


def rank_chart(m: pd.DataFrame, by: str, k: int, height: int) -> go.Figure:
    col, when, xtitle = RANKS[by]
    s = m.dropna(subset=[col]).sort_values(col)
    pick = pd.concat([s.head(k), s.tail(k)])
    fmt = "+.0%" if pick[col].abs().max() > 0.25 else "+.1%"
    fig = go.Figure(go.Bar(y=pick.metro, x=pick[col], orientation="h", marker=dict(color=np.where(pick[col] >= 0, BLUE, RED).tolist()), width=0.6,
                           text=[format(v, fmt) for v in pick[col]], textposition="outside", textfont=dict(color=INK, size=11), cliponaxis=False,
                           customdata=pick.value, hovertemplate="%{y}: %{x:" + fmt + "}<br>typical home $%{customdata:,.0f}<extra></extra>"))
    lo, hi = min(float(pick[col].min()), 0.0), float(pick[col].max())
    span = hi - lo
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    fig.update_xaxes(tickformat="+.0%", showgrid=True, title=xtitle, range=[lo - span * 0.16 if lo < 0 else 0, hi + span * 0.16])
    fig.update_yaxes(showgrid=False, tickfont=dict(size=11), ticksuffix="  ")
    down = int((s[col] < 0).sum())
    title = f"{down} of the {len(s)} largest metros are cheaper {when}" if down else f"All {len(s)} largest metros are dearer {when}"
    return titled(fig, title, f"The {k} weakest and {k} strongest of the 100 largest metro areas.", height)


MEASURES = ["Home value", "Indexed, start = 100", "Change on a year earlier"]


def compare_chart(hist: pd.DataFrame, picks: list[str], measure: str, year: int) -> go.Figure:
    fig = go.Figure()
    for i, name in enumerate(picks):
        g = hist[(hist.metro == name) & (hist.date >= f"{year}-01-01")]
        short = name.split(",")[0]
        if measure == MEASURES[1]:
            y, tpl = g.value / g.value.iloc[0] * 100, short + ": %{y:.0f}<extra></extra>"
        elif measure == MEASURES[2]:
            g = g.dropna(subset=["yoy"])
            y, tpl = g.yoy, short + ": %{y:+.1%}<extra></extra>"
        else:
            y, tpl = g.value, short + ": $%{y:,.0f}<extra></extra>"
        fig.add_trace(go.Scatter(x=g.date, y=y, mode="lines", name=name, line=dict(color=SERIES[i % 8]), hovertemplate=tpl))
    if measure == MEASURES[1]:
        fig.add_hline(y=100, line=dict(color=AXIS, width=1))
        fig.update_yaxes(title=f"Typical home value, {year} = 100")
        title, sub = f"Growth since {year} in the selected metros", f"Each line starts at 100 in January {year}, so the lines compare growth, not price level."
    elif measure == MEASURES[2]:
        fig.add_hline(y=0, line=dict(color=AXIS, width=1))
        fig.update_yaxes(tickformat="+.0%", title="Change on a year earlier")
        title, sub = "Yearly growth in the selected metros", "Year-on-year change in the Zillow Home Value Index."
    else:
        fig.update_yaxes(tickprefix="$", tickformat="~s", title="Typical home value")
        title, sub = "Home values in the selected metros", "Zillow Home Value Index, monthly."
    fig.update_layout(hovermode="x unified")
    return titled(fig, title, sub, 400)


def region_forecast(region: str) -> go.Figure:
    r = nxt[nxt.region == region].iloc[0]
    h = us[["date", "value"]] if region == "United States" else hist.loc[hist.metro == region, ["date", "value"]]
    h = h[h.date >= "2019-01-01"]
    end = h.date.iloc[-1] + pd.DateOffset(months=12)
    top, bottom = r.now * (1 + r.hi), r.now * (1 + r.lo)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=h.date, y=h.value, mode="lines", name="Typical home value", line=dict(color=INK, width=2), hovertemplate="$%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[h.date.iloc[-1], end, end, h.date.iloc[-1]], y=[r.now, top, bottom, r.now], mode="lines", fill="toself", fillcolor=rgba(BLUE, 0.16),
                             line=dict(width=0), name="80% range", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[h.date.iloc[-1], end], y=[r.now, r.forecast_12m], mode="lines+markers", name="12-month forecast", line=dict(color=BLUE, width=2.4),
                             marker=dict(size=[0, 10], color=BLUE), hovertemplate="$%{y:,.0f}<extra></extra>"))
    for y, txt, color in ((top, f"{r.hi:+.1%}", INK2), (r.forecast_12m, f"<b>{r.growth:+.1%}</b>", BLUE), (bottom, f"{r.lo:+.1%}", INK2)):
        fig.add_annotation(x=end, y=y, text=" " + txt, showarrow=False, xanchor="left", font=dict(color=color, size=12))
    fig.update_xaxes(range=[h.date.iloc[0], end + pd.DateOffset(months=22 if PHONE else 11)], dtick="M24", tickformat="%Y")
    fig.update_yaxes(tickprefix="$", tickformat="~s", title="Typical home value")
    where = "The US" if region == "United States" else region.split(",")[0]
    return titled(fig, f"{where}: {r.growth:+.1%} expected over 12 months, likely between {r.lo:+.1%} and {r.hi:+.1%}",
                  f"From {compact(r.now, '$')} today to {compact(r.forecast_12m, '$')}. The range is how far this model's past forecasts landed from the outcome, 8 times out of 10.", 380)


def forecast_ranges(f: pd.DataFrame, what: str, height: int) -> go.Figure:
    f = f.sort_values("growth")
    fig = go.Figure()
    for r in f.itertuples():
        fig.add_shape(type="line", x0=r.lo, x1=r.hi, y0=r.region, y1=r.region, line=dict(color=rgba(BLUE, 0.28), width=6))
    fig.add_trace(go.Scatter(x=f.growth, y=f.region, mode="markers", name="Forecast change over 12 months", marker=dict(size=10, color=BLUE),
                             customdata=np.stack([f.lo, f.hi, f.forecast_12m], axis=1),
                             hovertemplate="%{y}: %{x:+.1%} (80% range %{customdata[0]:+.1%} to %{customdata[1]:+.1%})<br>to $%{customdata[2]:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", line=dict(color=rgba(BLUE, 0.28), width=6), name="80% range"))
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    fig.update_xaxes(tickformat="+.0%", showgrid=True, title="Expected change in typical home value, next 12 months")
    fig.update_yaxes(showgrid=False, tickfont=dict(size=11), ticksuffix="  ")
    both = int(((f.lo < 0) & (f.hi > 0)).sum())
    return titled(fig, f"For {both} of these {len(f)} metros the 80% range includes both a rise and a fall",
                  f"{what}. The range comes from how far past forecasts landed from the outcome.", height)


def thin_labels(fig: go.Figure) -> go.Figure:
    """Drop point labels that would sit on top of one another (the names stay in the hover)."""
    for t in fig.data:
        if t.type == "scatter" and t.mode == "text":
            x, y = np.asarray(t.x, dtype=float), np.asarray(t.y, dtype=float)
            dx, dy = (np.ptp(x) or 1) * (0.34 if PHONE else 0.16), (np.ptp(y) or 1) * (0.09 if PHONE else 0.07)
            keep: list[int] = []
            for i in np.argsort(-np.abs(y - np.median(y))):
                if all(abs(x[i] - x[j]) > dx or abs(y[i] - y[j]) > dy for j in keep):
                    keep.append(int(i))
            t.update(x=x[keep], y=y[keep], text=[t.text[i] for i in keep])
    return fig


def money(df: pd.DataFrame, cols: list[str], pcts: list[str] = ()):
    """Whole dollars and one-decimal percentages, still sortable as numbers."""
    return df.style.format({**{c: "${:,.0f}" for c in cols}, **{c: "{:+.1%}" for c in pcts}})


# ---- page --------------------------------------------------------------------------------------
hero(st, "Housing Market Analytics",
     "Twenty-six years of US home values for the 100 largest metro areas, and 2,930 individual house sales, used to answer three questions: "
     "where prices are heading, which markets and sales are out of line, and what a single feature is really worth.",
     [f"Zillow indices to {R['as_of']}", f"{am['n_sales']:,} Ames house sales", "Forecasting", "Anomaly detection", "Like-for-like testing"])
st.markdown(EXTRA_CSS, unsafe_allow_html=True)

kpis(st, [
    ("Typical US home value", compact(mk["us_value"], "$"), f"{mk['us_yoy']:+.1%} in a year", "up" if mk["us_yoy"] > 0 else "down"),
    ("Large metros falling", f"{mk['n_falling']} of {mk['n_metros']}", "cheaper than a year ago"),
    ("Forecast miss, a year ahead", pct(fc["mape_12"][best]), f"{pct(fc['mape_12']['No change'])} assuming no change"),
    ("Unusual sales flagged", f"{sa['n_flags']} of {sa['n']:,}", f"{pct(sa['non_normal_among_flags'], 0)} were non-standard deals"),
    ("What a fireplace adds", f"about {pct(fp['dr_pct'], 0)}", f"not the {pct(fp['naive_pct'], 0)} a simple comparison shows"),
])

tabs = st.tabs(["Market today", "Forecasting", "Anomaly detection", "Like-for-like test", "Data and method"])

# ================================================================================================
with tabs[0]:
    note(st, f"<b>A split market.</b> The typical US home is up {mk['us_since_2019']:.0%} since the end of 2019 and {mk['us_yoy']:+.1%} in the last year. "
             f"{mk['top_yoy']['metro']} is up {mk['top_yoy']['yoy']:+.1%} while {mk['bottom_yoy']['metro']} is down {abs(mk['bottom_yoy']['yoy']):.1%}. "
             f"The metros that rose most in the pandemic have fallen back the most since (rank correlation {mk['boom_since_corr']:.2f}).")
    year = st.select_slider("Show history from", options=[2000, 2005, 2010, 2015, 2019, 2022], value=2000, key="year",
                            help="Applies to the two national charts and to the metro comparison further down.")
    u = us[us.date >= f"{year}-01-01"]
    c1, c2 = st.columns(2)
    with c1:
        show(retitle(charts.us_value(u, D["us_forecast_path"], fc), height=340), "usv")
    with c2:
        show(retitle(charts.us_yoy(u, mk), height=340), "usy")

    section("Where: states and metros")
    MAPS = {"1-year change": "yoy", "Change since end of 2019": "since_2019", "Typical home value": "value"}
    map_by = st.radio("Colour the map by", list(MAPS), horizontal=True, key="map_by")
    c1, c2 = st.columns(2)
    with c1:
        show(map_chart(D["states"], MAPS[map_by]), "map")
    with c2:
        show(retitle(thin_labels(charts.boom_vs_since(m, mk)), "The metros that boomed hardest have given back the most since",
                     f"Each point is one of the 100 largest metros; hover for its name. Rank correlation {mk['boom_since_corr']:.2f}.", 330 if PHONE else 372), "boom")

    c1, c2 = st.columns(2)
    with c1:
        rank_by = st.selectbox("Rank metros by", list(RANKS), key="rank_by")
    with c2:
        k = st.slider("Metros shown at each end", 5, 12, 8, key="k")
    h_rank = 120 + 2 * k * 24
    c1, c2 = st.columns(2)
    with c1:
        show(rank_chart(m, rank_by, k, h_rank), "rank")
    with c2:
        f_ptr = retitle(charts.price_to_rent(m, mk, k), subtitle=f"Price-to-rent ratio: the {k} lowest and {k} highest of the 100 largest metros.", height=h_rank)
        f_ptr.update_yaxes(ticksuffix="  ")
        f_ptr.layout.annotations[0].update(y=1, yanchor="bottom")
        f_ptr.layout.shapes[0].update(layer="below")
        show(f_ptr, "ptr")

    section("Compare metros", "Pick up to six metro areas. The start year above sets where the lines begin.")
    c1, c2 = st.columns([3, 2])
    with c1:
        picks = st.multiselect("Metros", m.metro.tolist(), default=["Austin, TX", "Syracuse, NY", "San Jose, CA", "Chicago, IL"], max_selections=6, key="picks")
    with c2:
        measure = st.radio("Measure", MEASURES, horizontal=True, key="measure")
    if picks:
        show(compare_chart(hist, picks, measure, year), "lines")
    else:
        st.info("Pick at least one metro area above to draw the comparison.")

    section("All 100 metros")
    c1, c2 = st.columns([3, 2])
    with c1:
        st_filter = st.multiselect("States (empty = all)", sorted(m.state.unique()), key="st_filter")
    with c2:
        only_falling = st.toggle("Only metros cheaper than a year ago", key="only_falling")
    t = m[m.state.isin(st_filter)] if st_filter else m
    t = t[t.yoy < 0] if only_falling else t
    if t.empty:
        st.info("No metro matches these filters. Clear the state filter or switch the toggle off.")
    else:
        st.caption(f"{len(t)} of {len(m)} metros. Click a column header to sort.")
        st.dataframe(money(t[["metro", "value", "yoy", "boom", "since", "rent", "price_to_rent"]].sort_values("value", ascending=False), ["value", "rent"], ["yoy", "boom", "since"]),
                     hide_index=True, width="stretch", height=320, column_config={
                         "metro": "Metro area", "value": "Typical home value", "yoy": "1-year change", "boom": "Dec 2019 to Jun 2022", "since": "Since Jun 2022",
                         "rent": "Typical rent / month", "price_to_rent": st.column_config.NumberColumn("Price-to-rent (years)", format="%.1f")})

# ================================================================================================
with tabs[1]:
    note(st, f"<b>Useful in steady years, blind at turning points.</b> Across {fc['n_forecasts']:,} test forecasts the best model missed by {pct(fc['mape_12'][best])} a year ahead, "
             f"{pct(fc['best_vs_nochange'], 0)} better than assuming no change. In 2020 to 2022 no model did better than {pct(fc['era_best']['2020 to 2022: boom and turn'], 0)}. "
             f"The current US forecast is {fc['us_growth']:+.1%} over 12 months (80% range {fc['us_lo']:+.1%} to {fc['us_hi']:+.1%}).")
    sc = D["forecast_scores"]
    horizon = st.radio("How far ahead", sorted(int(h) for h in sc.h.unique()), index=2, horizontal=True, format_func=lambda h: f"{h} months", key="horizon")
    at = sc[sc.h == horizon].sort_values("mean")
    base = float(at.loc[at.model == "No change", "mean"].iloc[0])
    kpis(st, [(r.model, pct(r["mean"]), "the benchmark to beat" if r.model == "No change" else f"{1 - r['mean'] / base:.0%} closer than no change",
               "" if r.model == "No change" else "up") for _, r in at.iterrows()])
    st.caption(f"Average miss {horizon} months ahead, over {fc['n_series']} series and {fc['n_origins']} start dates. Lower is better.")
    c1, c2 = st.columns(2)
    with c1:
        f_h = charts.forecast_horizon(sc)
        f_h.add_vline(x=horizon, line=dict(color=AXIS, width=1, dash="dot"))
        show(retitle(f_h, height=390), "fh")
    with c2:
        show(retitle(charts.forecast_eras(D["forecast_by_era"]), height=390), "fe")

    section("One forecast at a time")
    c1, c2 = st.columns(2)
    with c1:
        models = list(charts.MODEL_COLOR)
        model = st.selectbox("Model to replay on the US index", models, index=models.index(best), key="model")
        show(retitle(charts.us_backtest(us, D["us_backtest"], model), height=380), "ub")
    with c2:
        regions = ["United States"] + m.sort_values("rank").metro.tolist()
        region = st.selectbox("Forecast for", regions, key="region")
        show(region_forecast(region), "rf")

    section("Forecasts for the metros")
    ORDERS = {"Largest metros": ("rank", True), "Strongest forecasts": ("growth", False), "Weakest forecasts": ("growth", True), "Widest ranges": ("width", False)}
    c1, c2 = st.columns(2)
    with c1:
        order = st.selectbox("Show", list(ORDERS), key="order")
    with c2:
        n_show = st.slider("Number of metros", 8, 30, 16, key="n_show")
    f = nxt[nxt.region != "United States"].merge(m[["metro", "rank"]], left_on="region", right_on="metro").assign(width=lambda d: d.hi - d.lo)
    f = f.sort_values(ORDERS[order][0], ascending=ORDERS[order][1]).head(n_show)
    h_f = 130 + n_show * 24
    c1, c2 = st.columns([3, 2])
    with c1:
        show(forecast_ranges(f, f"{order}, {n_show} shown", h_f), "mf")
    with c2:
        tbl = f.sort_values("growth", ascending=False).assign(range=lambda d: [f"{a:+.1%} to {b:+.1%}" for a, b in zip(d.lo, d.hi)])
        st.dataframe(money(tbl[["region", "forecast_12m", "growth", "range"]], ["forecast_12m"], ["growth"]), hide_index=True, width="stretch",
                     height=min(h_f + 64, 38 + 35 * n_show) if not PHONE else 320,
                     column_config={"region": "Metro area", "forecast_12m": "In 12 months", "growth": "Change", "range": "80% range"})
    note(st, "The index is smoothed, which makes momentum easy to forecast and turning points invisible until after they happen. "
             "Zillow also revises history, so this test is somewhat kinder than real life.", "warn")

# ================================================================================================
with tabs[2]:
    note(st, f"<b>Two levels of monitoring.</b> Markets: {ma['n_metros_ever']} of 100 large metros have at some point moved more than 3 robust standard deviations from the pack; none does today. "
             f"Sales: {sa['n_flags']} of {sa['n']:,} Ames sales were priced far from what their features predict, and {pct(sa['non_normal_among_flags'], 0)} of those were foreclosures, "
             f"family transfers or unfinished homes, {sa['lift']:.1f} times the base rate, although the sale type was never shown to the model.")
    section("Markets that leave the pack", "A metro is flagged in a month when its yearly growth is further from the median metro than the threshold allows.")
    top3 = [x["metro"] for x in ma["most_flagged"][:3]]
    c1, c2 = st.columns([3, 2])
    with c1:
        watch = st.multiselect("Metros to trace against the pack (up to 3)", m.metro.tolist(), default=top3, max_selections=3, key="watch")
    with c2:
        m_thr = st.slider("Market flag threshold (robust standard deviations)", 2.0, 4.0, 3.0, 0.25, key="m_thr")
    mz = D["market_z"]
    hit = mz[mz.z.abs() > m_thr]
    today = mz[(mz.date == mz.date.max()) & (mz.z.abs() > m_thr)]
    most = hit.metro.value_counts()
    kpis(st, [("Metro-months flagged", f"{len(hit):,}", f"{len(hit) / len(mz):.1%} of {len(mz):,}"),
              ("Metros flagged at least once", f"{hit.metro.nunique()} of {mz.metro.nunique()}", f"threshold {m_thr:g}"),
              ("Flagged most often", most.index[0].split(",")[0] if len(most) else "none", f"{int(most.iloc[0])} months" if len(most) else "no metro crosses the line"),
              ("Flagged today", str(len(today)), ", ".join(x.split(",")[0] for x in today.metro[:4]) + (" ..." if len(today) > 4 else "") if len(today) else "every metro inside the range")])
    if not watch:
        st.info("Pick up to three metros above to trace them against the pack. The chart shows the pack on its own for now.")
    show(retitle(charts.yoy_fan(D["yoy_distribution"], hist, watch),
                 subtitle="Year-on-year growth. The band holds the middle 80% of the 100 largest metros; the coloured lines are the metros picked above."), "fan")
    c1, c2 = st.columns(2)
    with c1:
        per_month = (mz.assign(flag=mz.z.abs() > m_thr).groupby("date").flag.sum().rename("n_flag").reset_index())
        f_t = charts.flags_over_time(per_month, ma)
        show(retitle(f_t, "Outliers cluster in the bust and recovery years" if len(hit) else "No metro crosses this threshold in any month",
                     f"Metros further than {m_thr:g} robust standard deviations from the median metro, in an average month of each year.", 330), "ft")
    with c2:
        f_n = charts.market_now(D["market_now"])
        f_n.layout.shapes[0].update(x0=-m_thr, x1=m_thr)
        f_n.update_xaxes(range=[min(-m_thr, float(D["market_now"].z.min())) - 0.4, max(m_thr, float(D["market_now"].z.max())) + 0.4])
        show(retitle(f_n, "Today every large metro sits inside the normal range" if today.empty else f"{len(today)} metros sit outside the normal range today",
                     f"One dot per metro, placed by how far its one-year growth is from the median. The shaded zone is the unflagged range (within {m_thr:g}).", 330), "now")

    section("Sales that do not fit their house", f"Ames, Iowa, {am['years'][0]} to {am['years'][1]}. Each sale is compared with the price a model expects from the house's features.")
    a_all = D["ames_scored"]
    hoods = ["All neighbourhoods"] + a_all.neighborhood.value_counts().index.tolist()
    c1, c2 = st.columns([2, 3])
    with c1:
        hood = st.selectbox("Neighbourhood", hoods, key="hood")
    with c2:
        s_thr = st.slider("Sale flag threshold (robust z)", 2.5, 5.0, 3.5, 0.25, key="s_thr")
    a = (a_all if hood == hoods[0] else a_all[a_all.neighborhood == hood]).copy()
    a["flag"] = a.z.abs() > s_thr
    a["flag_kind"] = np.where(~a.flag, "", np.where(a.z < 0, "Sold far below expected", "Sold far above expected"))
    fl = a[a.flag]
    nn_flags = float((fl.sale_condition != "Normal").mean()) if len(fl) else 0.0
    nn_base = float((a.sale_condition != "Normal").mean())
    sa2 = {**sa, "n": len(a), "n_flags": len(fl), "n_low": int((fl.z < 0).sum()), "non_normal_among_flags": nn_flags, "non_normal_base": nn_base}
    kpis(st, [("Sales flagged", f"{len(fl)} of {len(a):,}", f"{len(fl) / len(a):.1%} of sales"),
              ("Sold far too cheaply", str(sa2["n_low"]), f"{len(fl) - sa2['n_low']} sold far too dearly"),
              ("Flags that are non-standard deals", pct(nn_flags, 0) if len(fl) else "n/a", f"{pct(nn_base, 0)} of all sales here"),
              ("Lift over the base rate", f"{nn_flags / nn_base:.1f}x" if len(fl) and nn_base else "n/a", "sale type was never shown to the model")])
    if fl.empty:
        st.info("No sale crosses this threshold here. Lower the threshold or pick another neighbourhood to see flagged sales.")
    c1, c2 = st.columns([3, 2])
    with c1:
        f_s = charts.ames_scatter(a, sa2)
        f_s.update_layout(legend=dict(y=-0.16, yanchor="top"))
        show(retitle(f_s, height=430 if PHONE else 640), "as")
    with c2:
        f_c = charts.ames_conditions(a, sa2)
        f_c.update_yaxes(ticksuffix="  ")
        f_c.update_xaxes(range=[0, max(float(a.groupby('sale_condition').flag.mean().max()), 0.02) * 1.75])
        show(retitle(f_c, "Unusual deals are flagged far more often than normal sales" if len(fl) else "Nothing flagged at this threshold",
                     "Share of sales flagged, by the sale type the assessor recorded.", 290), "ac")
        f_r = charts.ames_residuals(a)
        for shp, x in zip(f_r.layout.shapes, (-s_thr, s_thr)):
            shp.update(x0=x, x1=x)
        f_r.layout.annotations[0].update(x=-s_thr)
        f_r.update_yaxes(tickvals=[1, 10, 100, 1000])
        show(retitle(f_r, "Bargains are more common than overpayments", "Gap between sale price and expected price; the lines are the flag threshold.", 262), "ar")
    if len(fl):
        st.markdown("##### Flagged sales")
        st.dataframe(money(fl.sort_values("z")[["pid", "price", "expected", "z", "area", "quality", "neighborhood", "sale_condition", "flag_kind"]], ["price", "expected"]),
                     hide_index=True, width="stretch", height=300, column_config={
                         "pid": st.column_config.NumberColumn("Parcel", format="%d"), "price": "Sold for", "expected": "Expected",
                         "z": st.column_config.NumberColumn("z", format="%.1f"), "area": "Living area (sq ft)", "quality": "Quality (1-10)",
                         "neighborhood": "Neighbourhood", "sale_condition": "Sale type", "flag_kind": "Flag"})

# ================================================================================================
with tabs[3]:
    note(st, f"<b>What is a fireplace worth?</b> Houses with one sell for {pct(fp['naive_pct'], 0)} more. But they are also bigger, newer and better built. "
             f"After pairing {fp['n_matched']:,} fireplace houses with similar houses without one, the difference is {pct(fp['match_pct'])}; regression gives {pct(fp['reg_pct'])}. "
             f"About nine tenths of the raw gap belongs to the house, not the fireplace.", "good")
    section("Try it yourself: compare like with like", "Narrow the two sliders so that only similar houses are compared, and watch the raw gap shrink towards the careful estimate.")
    g = D["fireplace_groups"]
    c1, c2 = st.columns(2)
    with c1:
        q_lo, q_hi = st.slider("Overall quality (1 = poor, 10 = excellent)", 1, 10, (1, 10), key="quality")
    with c2:
        a_lo, a_hi = st.slider("Living area (sq ft)", 300, 4400, (300, 4400), 100, key="area")
    d = g[g.quality.between(q_lo, q_hi) & g.area.between(a_lo, a_hi)]
    w, wo = d[d.has_fireplace == 1], d[d.has_fireplace == 0]
    ok = len(w) >= 5 and len(wo) >= 5
    gap = w.price.mean() / wo.price.mean() - 1 if ok else float("nan")
    kpis(st, [("Houses compared", f"{len(d):,}", f"{len(w):,} with a fireplace, {len(wo):,} without"),
              ("Average price with a fireplace", compact(w.price.mean(), "$") if ok else "n/a", "in this selection"),
              ("Average price without", compact(wo.price.mean(), "$") if ok else "n/a", "in this selection"),
              ("Raw gap in this selection", f"{gap:+.0%}" if ok else "n/a", f"{pct(fp['naive_pct'], 0, signed=True)} over all houses"),
              ("Careful estimate", f"{fp['dr_pct']:+.1%}", "matching plus regression")])
    c1, c2 = st.columns(2)
    with c1:
        if ok:
            which = "all normal sales" if (q_lo, q_hi, a_lo, a_hi) == (1, 10, 300, 4400) else f"houses of quality {q_lo} to {q_hi} and {a_lo:,} to {a_hi:,} sq ft"
            show(retitle(charts.fireplace_prices(d), f"Among {which}, fireplace houses sell for {gap:+.0%} more",
                         "Distribution of sale prices by whether the house has a fireplace. The box marks the middle half.", 432), "fpp")
        else:
            st.info("Fewer than five houses on one side of this selection, so there is nothing fair to compare. Widen the quality or area range.")
    with c2:
        f_b = charts.fireplace_balance(D["fireplace_balance"], fp)
        f_b.update_layout(legend=dict(y=-0.2, yanchor="top"))
        show(retitle(f_b, subtitle="How different the two groups are on each feature. Inside the shaded zone (within 0.1) the comparison is fair.", height=390), "fpb")

    section("Four estimates of the premium")
    c1, c2 = st.columns([3, 2])
    with c1:
        est = D["fireplace_estimates"]
        methods = st.multiselect("Methods shown", est.method.tolist(), default=est.method.tolist(), key="methods")
        if methods:
            f_e = charts.fireplace_estimates(est[est.method.isin(methods)], fp)
            colors = [charts.MUTED if v == "Simple comparison of averages" else BLUE for v in f_e.data[0].y]
            f_e.update_traces(marker=dict(color=colors))
            f_e.update_xaxes(title="Price difference (95% interval)" if PHONE else "Price difference against houses without a fireplace (95% interval)")
            f_e.update_yaxes(ticksuffix="  ")
            show(retitle(f_e, height=96 + 52 * len(methods)), "fpe")
        else:
            st.info("Pick at least one method to show its estimate.")
    with c2:
        kpis(st, [("Matched pairs", f"{fp['n_matched']:,}", f"{pct(fp['matched_share'], 0)} of fireplace houses found a match"),
                  ("Worth per house", compact(fp["match_dollars"], "$"), "matched-pair difference")])
        note(st, "This is observational data: nobody assigned fireplaces at random. Matching and regression can only balance the features that were recorded. "
                 "Anything unrecorded that goes with a fireplace would still be counted in the premium, so treat it as an upper bound. "
                 f"{fp['n_controls_used']} comparison houses were reused across pairs, which makes the matched interval a little too narrow.", "warn")
        note(st, f"<b>How to read the chart.</b> The three careful methods land between {fp['reg_pct']:+.1%} and {fp['match_pct']:+.1%} and their intervals overlap. "
                 f"The simple comparison ({fp['naive_pct']:+.0%}) is nowhere near them: most of it is the house, not the fireplace.")

# ================================================================================================
with tabs[4]:
    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True, key="card_data"):
            st.markdown(f"""<div class='ct'>Data</div><div class='method' style='margin-top:8px'>
<p><b>Zillow Home Value Index (ZHVI).</b> Typical value of homes in the middle third of the market, smoothed and seasonally adjusted, monthly from {R['start']} to {R['as_of']}
for {R['n_metros_file']} metro areas and all states. The 100 largest metros are analysed.</p>
<p><b>Zillow Observed Rent Index (ZORI).</b> Typical asking rent, from 2015. Source: zillow.com/research/data.</p>
<p><b>Ames housing data.</b> De Cock (2011), <i>Journal of Statistics Education</i> 19(3): {am['n_sales']:,} residential sales in Ames, Iowa, {am['years'][0]} to {am['years'][1]}, with about 80 features per house.</p>
<p><b>Coverage.</b> {R['n_months']} months of values. In 2000, {R['missing_share_2000']:.0%} of the metro series in the file had not started yet; in the latest month none is missing.</p>
<p><b>Where the numbers come from.</b> Every figure on this page is read from the saved results of the analysis scripts, so the page, the PDF report and the showcase sheets always agree.</p>
</div>""", unsafe_allow_html=True)
    with c2:
        with st.container(border=True, key="card_method"):
            st.markdown(f"""<div class='ct'>Method</div><div class='method' style='margin-top:8px'>
<p><b>Forecasting.</b> Four models; {fc['n_series']} series; {fc['n_origins']} start dates, twice a year from 2011; horizons of 3, 6 and 12 months; each forecast uses earlier data only.
The 80% range is taken from the spread of past errors and covered {pct(fc['interval_in_sample_coverage'], 0)} of past outcomes.</p>
<p><b>Market flags.</b> A metro's yearly growth against the median of the 100 largest metros that month, scaled by the median absolute deviation; threshold 3.</p>
<p><b>Sale flags.</b> A log-price regression on size, quality, condition, age, basement, garage, bathrooms, lot, neighbourhood, building type and year, predicted out of fold (5 folds); threshold 3.5.</p>
<p><b>Like-for-like test.</b> Logistic propensity score, nearest-neighbour matching with replacement inside a caliper, bootstrap interval over pairs; plus regression with robust standard errors.</p>
</div>""", unsafe_allow_html=True)

    section("Browse the tables behind the charts")
    TABLES = {
        "Metro areas (100 rows)": (m, "One row per metro area: value, changes, rent and price-to-rent ratio."),
        "States": (D["states"].drop(columns=["code"]), "One row per state and D.C."),
        "Forecasts for the next 12 months": (nxt, "Forecast and 80% range for the US and each metro."),
        "Forecast test: average miss by model and horizon": (D["forecast_scores"], "Mean and median absolute percentage error."),
        "US backtest: every test forecast": (D["us_backtest"], "Each forecast of the US index, with what actually happened."),
        "Ames house sales, scored": (D["ames_scored"], "Every sale with its expected price, z-score and flag."),
        "Fireplace: balance before and after matching": (D["fireplace_balance"], "Standardised gap between the two groups on each feature."),
    }
    c1, c2 = st.columns([3, 2])
    with c1:
        table = st.selectbox("Table", list(TABLES), key="table")
    df, what = TABLES[table]
    with c2:
        find = st.text_input("Filter rows containing", key="find", placeholder="for example: TX, Austin, Family")
    if find:
        df = df[df.astype(str).apply(lambda col: col.str.contains(find, case=False, regex=False)).any(axis=1)]
    if df.empty:
        st.info("No row contains that text. Clear the filter box to see the whole table.")
    else:
        st.caption(f"{what} {len(df):,} rows, {df.shape[1]} columns.")
        st.dataframe(df.style.format(precision=3, thousands=","), hide_index=True, width="stretch", height=360)
        st.download_button("Download this table as CSV", df.to_csv(index=False).encode("utf-8"), file_name="housing_table.csv", mime="text/csv", key="dl")

footer(st, f"Data as of {R['as_of']} · Sources: Zillow Research (ZHVI, ZORI), Ames housing data (De Cock, 2011) · Built with Python, pandas, statsmodels, scikit-learn, Plotly and Streamlit")
