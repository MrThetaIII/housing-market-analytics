"""Build the showcase sheets: ten 16:9 presentation images, in English or Arabic.

Run:  python src/showcase.py --lang en     ->  showcase/en/*.png
      python src/showcase.py --lang ar     ->  showcase/ar/*.png   (same file names)

Every number on the sheets is read from outputs/results.json or the processed tables.
The sheets reuse the figures in charts.py and add a few small ones made for a slide.
Needs an installed Chromium browser (Chrome, Brave or Edge), like the PDF figures.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import style  # noqa: E402
from style import AXIS, BLUE, INK, INK2, L, T, band, compact, pct, rgba  # noqa: E402

P = ROOT / "data" / "processed"
NAMES = ["01_project_at_a_glance", "02_market_today", "03_split_market", "04_price_against_rent", "05_forecast_accuracy",
         "06_forecast_next_year", "07_markets_leaving_the_pack", "08_sales_that_do_not_fit", "09_what_a_fireplace_is_worth",
         "10_conclusions"]


def build(lang: str) -> None:
    style.set_lang(lang)
    import charts
    import sheets
    from sheets import Sheet, card, panel, pipeline, row, stack, tiles
    ar = style.LANG == "ar"
    n = charts.n                                                    # keeps a signed number left-to-right inside a chart string

    def lt(text) -> str:
        """Signed numbers and Latin names keep their order inside Arabic HTML."""
        return f"<span class='ltr'>{text}</span>" if ar else str(text)

    sg = lambda v, d=1: lt(f"{v:+.{d}%}")                           # signed percentage for HTML
    city = lambda name: name.split(",")[0]
    rd = lambda name: pd.read_parquet(P / f"{name}.parquet")
    R = json.loads((ROOT / "outputs" / "results.json").read_text(encoding="utf-8"))
    mk, fc, ma, sa, fp, am = (R[k] for k in ("market", "forecast", "market_anomalies", "sale_anomalies", "fireplace", "ames"))
    us, m, hist, dist, a = rd("us"), rd("metros"), rd("metro_history"), rd("yoy_distribution"), rd("ames_scored")
    states, scores, eras, bt = rd("states"), rd("forecast_scores"), rd("forecast_by_era"), rd("us_backtest")
    path, nxt, est, bal, now = rd("us_forecast_path"), rd("forecast_next"), rd("fireplace_estimates"), rd("fireplace_balance"), rd("market_now")
    best = fc["best_model"]
    as_of = pd.Timestamp(R["as_of"])
    date_txt = T(as_of.strftime("%d %b %Y").lstrip("0"), lt(as_of.strftime("%d/%m/%Y")))
    n_models, horizons = scores.model.nunique(), sorted(int(h) for h in scores.h.unique())
    y0, y1 = int(bt.origin.dt.year.min()), int(bt.origin.dt.year.max())
    era_turn = charts.ERAS[1]
    top3 = [x["metro"] for x in ma["most_flagged"][:3]]
    n_figs = len(list((ROOT / "reports" / "figures").glob("*.png")))
    try:
        import pymupdf
        n_pages = len(pymupdf.open(ROOT / "reports" / "Housing_Market_Analytics_Report.pdf"))
    except Exception:
        n_pages = None
    up_state, dn_state = states.sort_values("yoy").iloc[-1], states.sort_values("yoy").iloc[0]
    hi_m, lo_m = city(mk["ptr_max"]["metro"]), city(mk["ptr_min"]["metro"])
    worst_bt = float(bt[bt.model == best].ape.max())
    both = int(((nxt[nxt.region != "United States"].lo < 0) & (nxt[nxt.region != "United States"].hi > 0)).sum())

    # ---- small helpers for the page -------------------------------------------------------------
    def spread_labels(fig: go.Figure, w: float, h: float) -> None:
        """Move point labels that would sit on top of each other (above, below, right or left of their point)."""
        logx, logy = fig.layout.xaxis.type == "log", fig.layout.yaxis.type == "log"
        fx = (lambda v: np.log10(np.asarray(v, dtype=float))) if logx else (lambda v: np.asarray(v, dtype=float))
        fy = (lambda v: np.log10(np.asarray(v, dtype=float))) if logy else (lambda v: np.asarray(v, dtype=float))
        pts = [t for t in fig.data if t.type == "scatter" and t.mode in ("markers", "text")]
        allx, ally = np.concatenate([fx(t.x) for t in pts]), np.concatenate([fy(t.y) for t in pts])
        xr = fig.layout.xaxis.range or [allx.min(), allx.max()]
        yr = fig.layout.yaxis.range or [ally.min(), ally.max()]
        sx, sy = (w - 110) / (xr[1] - xr[0]), (h - 95) / (yr[1] - yr[0])
        dots = np.column_stack([(allx - xr[0]) * sx, (ally - yr[0]) * sy])
        for t in fig.data:
            if t.type != "scatter" or t.mode != "text":
                continue
            px, py = (fx(t.x) - xr[0]) * sx, (fy(t.y) - yr[0]) * sy
            placed, out = [], []
            for i in np.argsort(-py):
                tw, th = len(str(t.text[i])) * 7.6 + 6, 17
                options = [("top center", 0, 15), ("bottom center", 0, -15), ("middle right", tw / 2 + 9, 0), ("middle left", -tw / 2 - 9, 0)]
                def cost(o):
                    cx, cy = px[i] + o[1], py[i] + o[2]
                    hit = sum(abs(cx - bx) < (tw + bw) / 2 and abs(cy - by) < th for bx, by, bw in placed)
                    near = int(((np.abs(dots[:, 0] - cx) < tw / 2) & (np.abs(dots[:, 1] - cy) < th / 2)).sum())
                    return hit * 10 + near
                best_o = min(options, key=cost)
                placed.append((px[i] + best_o[1], py[i] + best_o[2], tw))
                out.append((i, best_o[0]))
            pos = [None] * len(out)
            for i, name in out:
                pos[i] = name
            t.textposition = pos

    def chart(fig: go.Figure, label: str, note: str = "", h: int = 300, legend: str = "", pad: bool = False, spread: float = 0) -> list:
        """A chart panel with slide-sized text. legend: '' keep, 'off' hide, 'below' move under the plot.
        pad: leave room between category labels and bars. spread: panel width in px, to untangle point labels."""
        fig = go.Figure(fig)
        if pad:
            fig.update_yaxes(ticksuffix="  ")
        if spread:
            spread_labels(fig, spread, h)
        fig.update_traces(textfont_size=13, selector=dict(type="bar"))
        fig.update_traces(textfont_size=12.5, selector=dict(mode="text"))
        if legend == "off":
            fig.update_layout(showlegend=False)
        elif legend == "below":
            fig.update_layout(legend=dict(y=-0.16, yanchor="top", x=0, xanchor="left"))
        return panel(fig, label, note, height=h)

    fit = lambda h, cut: h - cut if ar else h                         # Arabic titles run a little taller

    def natural(*blocks) -> list:
        """Blocks kept at their own height (a plain row would stretch to share the page)."""
        out: list = ["<div style='flex:0 0 auto;display:flex;flex-direction:column'>"]
        for b in blocks:
            out += b
        return out + ["</div>"]

    def chips(items: list[tuple[str, str]]) -> list:
        """One shared legend for the charts under it: (colour, name)."""
        cells = "".join(f"<span style='display:inline-flex;align-items:center;gap:8px;margin-inline-end:28px;font-size:16px;color:#444'>"
                        f"<i style='width:14px;height:14px;border-radius:3px;background:{c};display:inline-block'></i>{t}</span>" for c, t in items)
        return [f"<div style='flex:0 0 auto;margin:-4px 0 -8px'>{cells}</div>"]

    def big(value: str, label: str, tone: str = BLUE) -> str:
        return (f"<div style='font-size:44px;font-weight:700;line-height:1.15;color:{tone};direction:ltr;text-align:{'right' if ar else 'left'}'>{value}</div>"
                f"<div style='font-size:16px;color:#666;line-height:1.4;margin:4px 0 12px'>{label}</div>")

    # ---- figures made for the sheets ---------------------------------------------------------------
    def us_zoom() -> go.Figure:
        u = us[us.date >= "2019-01-01"]
        end = path.iloc[-1]
        fig = go.Figure()
        band(fig, path.date, path.lo, path.hi, BLUE, name=L("80% range", "نطاق 80%"))
        fig.add_trace(go.Scatter(x=u.date, y=u.value, mode="lines", name=L("Typical US home value", "قيمة المنزل الأمريكي النموذجي"), line=dict(color=INK, width=2.4)))
        fig.add_trace(go.Scatter(x=path.date, y=path.forecast, mode="lines", name=L("12-month forecast", "توقّع 12 شهرًا"), line=dict(color=BLUE, width=2.8)))
        for y, txt, col in ((end.hi, f"{fc['us_hi']:+.1%}", INK2), (end.forecast, f"{fc['us_growth']:+.1%}", BLUE), (end.lo, f"{fc['us_lo']:+.1%}", INK2)):
            fig.add_annotation(x=end.date, y=y, text=f" <b>{txt}</b>" if col == BLUE else f" {txt}", showarrow=False, xanchor="left", font=dict(color=col))
        fig.add_annotation(x=u.date.iloc[-1], y=u.value.iloc[-1], text=compact(fc["us_now"], "$"), showarrow=False, yshift=16, xanchor="right", font=dict(color=INK))
        fig.update_xaxes(range=[u.date.iloc[0], end.date + pd.DateOffset(months=11)], dtick="M12", tickformat="%Y")
        fig.update_yaxes(tickprefix="$", tickformat="~s", range=[u.value.min() * 0.96, float(path.hi.max()) * 1.04])
        return fig

    def rent_vs_price() -> go.Figure:
        d = m.dropna(subset=["price_to_rent"])
        xs = np.array([d.rent.min() * 0.92, d.rent.max() * 1.08])
        fig = go.Figure()
        med = mk["ptr_median"]
        for ratio, dash, txt in ((mk["ptr_min"]["price_to_rent"], "dot", L(f"{mk['ptr_min']['price_to_rent']:.0f} years of rent", f"إيجار {mk['ptr_min']['price_to_rent']:.0f} سنة")),
                                 (med, "solid", L(f"median: {med:.0f} years", f"الوسيط: {med:.0f} سنة")),
                                 (mk["ptr_max"]["price_to_rent"], "dot", L(f"{mk['ptr_max']['price_to_rent']:.0f} years of rent", f"إيجار {mk['ptr_max']['price_to_rent']:.0f} سنة"))):
            fig.add_trace(go.Scatter(x=xs, y=ratio * 12 * xs, mode="lines", line=dict(color=AXIS, width=1.4, dash=dash), showlegend=False, hoverinfo="skip"))
            fig.add_annotation(x=np.log10(xs[1]), y=np.log10(ratio * 12 * xs[1]), text=" " + txt, showarrow=False, xanchor="left", yanchor="middle",
                               font=dict(color=INK2))
        fig.add_trace(go.Scatter(x=d.rent, y=d.value, mode="markers", marker=dict(size=10, color=rgba(BLUE, 0.7)), showlegend=False))
        s = d.sort_values("price_to_rent")
        lab = pd.concat([s.tail(4), s.head(2), d[d["rank"] == 1]]).drop_duplicates("metro")
        fig.add_trace(go.Scatter(x=lab.rent, y=lab.value, mode="text", text=[city(t) for t in lab.metro], showlegend=False,
                                 textposition=["top center" if r > med else "bottom center" for r in lab.price_to_rent], textfont=dict(color=INK)))
        fig.update_xaxes(type="log", title=L("Typical monthly rent", "الإيجار الشهري النموذجي"), tickvals=[1200, 1500, 2000, 2500, 3000, 3500],
                         ticktext=["$1.2K", "$1.5K", "$2K", "$2.5K", "$3K", "$3.5K"], showgrid=True, range=[np.log10(xs[0]), np.log10(xs[1] * 1.42)])
        fig.update_yaxes(type="log", title=L("Typical home value", "قيمة المنزل النموذجي"), tickvals=[200000, 300000, 500000, 750000, 1000000, 1500000],
                         ticktext=["$200K", "$300K", "$500K", "$750K", "$1M", "$1.5M"], range=[np.log10(d.value.min() * 0.85), np.log10(mk["ptr_max"]["price_to_rent"] * 12 * xs[1] * 1.08)])
        return fig

    sheets_: list = []

    # ---- 1. project at a glance ---------------------------------------------------------------------
    s = Sheet(T("US home prices, from the national trend down to a single sale", "أسعار المنازل الأمريكية: من الاتجاه الوطني إلى الصفقة الواحدة"),
              T(f"Public Zillow and Ames, Iowa data turned into a tested 12-month forecast, alerts for unusual markets and sales, and a fair price for one home feature.",
                "بيانات عامة من Zillow ومن مدينة Ames بولاية Iowa، تحوّلت إلى توقّع مُختبَر لـ12 شهرًا، وتنبيهات للأسواق والصفقات غير المعتادة، وسعر منصف لميزة واحدة في المنزل."))
    s.add(tiles([(f"{R['n_months']}", T("months of home values, from 2000", "شهرًا من قيم المنازل منذ عام 2000")),
                 (f"{mk['n_metros']}", T("largest US metro areas followed", "أكبر منطقة حضرية أمريكية تحت المتابعة")),
                 (f"{len(states)}", T("states and D.C. on the map", "ولاية ومقاطعة العاصمة على الخريطة")),
                 (f"{am['n_sales']:,}", T("individual house sales", "صفقة بيع منزل مفردة")),
                 (f"{fc['n_forecasts']:,}", T("past forecasts scored", "توقّعًا سابقًا جرى تقييمه")),
                 (compact(mk["us_value"], "$"), T("typical US home today", "قيمة المنزل الأمريكي النموذجي اليوم"))], accent=(0, 5)))
    s.add(pipeline([
        (T("Collect", "الجمع"), T("Zillow home value and rent files, Ames sales", "ملفات Zillow للقيم والإيجارات، وصفقات Ames"), "grey"),
        (T("Clean", "التنظيف"), T("reshape to monthly tables, check gaps", "جداول شهرية وفحص الفجوات"), "grey"),
        (T("Describe", "الوصف"), T("US, states, metros, price against rent", "الدولة والولايات والمناطق، والسعر مقابل الإيجار"), "blue"),
        (T("Forecast", "التوقّع"), T(f"{n_models} models tested on the past", f"{n_models} نماذج تُختبر على الماضي"), "blue"),
        (T("Flag", "الرصد"), T("markets and sales that are out of line", "أسواق وصفقات خارجة عن المألوف"), "blue"),
        (T("Compare fairly", "المقارنة المنصفة"), T("what a fireplace adds, like for like", "ما تضيفه المدفأة بين منازل متشابهة"), "blue"),
        (T("Deliver", "التسليم"), T("dashboard, PDF report, these sheets", "لوحة معلومات وتقرير PDF وهذه الشرائح"), "aqua"),
    ], label=T("From public files to answers", "من الملفات العامة إلى الإجابات"),
        legend=[(T("public data", "بيانات عامة"), "grey"), (T("analysis", "التحليل"), "blue"), (T("deliverables", "المخرجات"), "aqua")]))
    s.add(row(
        card(T("Questions asked", "الأسئلة المطروحة"), [
            T("Where do home values stand, and how even is the picture?", "أين تقف قيم المنازل، وهل الصورة واحدة في كل مكان؟"),
            T("How far can a 12-month forecast be trusted?", "إلى أي حد يمكن الوثوق بتوقّع لـ12 شهرًا؟"),
            T("Which markets have left the national pattern?", "أي الأسواق خرجت عن النمط الوطني؟"),
            T("Which sales are priced far from what the house suggests?", "أي الصفقات سُعّرت بعيدًا عمّا توحي به مواصفات المنزل؟"),
            T("What is one feature really worth, once like is compared with like?", "كم تساوي ميزة واحدة فعلًا عند مقارنة المثيل بالمثيل؟"),
            T("And how sure is each answer?", "وما مدى الثقة في كل إجابة؟")]),
        card(T("Methods", "الطرق"), [
            T(f"Walk-forward test: {fc['n_series']} series, {fc['n_origins']} start dates, {y0} to {y1}", f"اختبار متدرّج عبر الزمن: {fc['n_series']} سلسلة و{fc['n_origins']} تاريخ بداية، من {y0} إلى {y1}"),
            T("Forecast ranges taken from past errors", "نطاقات التوقّع مأخوذة من أخطاء الماضي"),
            T("Robust z-scores (median based) for markets", "درجات معيارية حصينة (مبنية على الوسيط) للأسواق"),
            T("A pricing model that scores houses it never saw", "نموذج تسعير يقيّم منازل لم يرها من قبل"),
            T("Propensity-score matching plus regression, with balance checks", "مطابقة المنازل المتشابهة مع انحدار، وفحص توازن المجموعتين"),
            T("A general Isolation Forest as the benchmark to beat", "خوارزمية Isolation Forest العامة معيارًا للمقارنة"),
            T("Bootstrap intervals around the estimates", "مجالات ثقة للتقديرات بإعادة السحب العشوائي")]),
        card(T("Deliverables", "المخرجات"), [
            T("Interactive Streamlit dashboard with filters on every tab", "لوحة معلومات تفاعلية بـStreamlit، بفلاتر في كل تبويب"),
            T(f"PDF report in English and Arabic{f', {n_pages} pages' if n_pages else ''}", f"تقرير PDF بالعربية والإنجليزية{f'، {n_pages} صفحة' if n_pages else ''}"),
            T(f"{n_figs} report figures and {len(NAMES)} showcase sheets", f"{n_figs} شكلًا في التقرير و{len(NAMES)} شرائح عرض"),
            T("Reproducible Python code, one command per step", "كود Python قابل لإعادة التشغيل، أمر واحد لكل خطوة"),
            T("Limits stated next to every result", "حدود كل نتيجة مذكورة بجانبها"),
            T("Stack: pandas, statsmodels, scikit-learn, Plotly, Streamlit, ReportLab", "الأدوات: pandas وstatsmodels وscikit-learn وPlotly وStreamlit وReportLab")]),
        widths=[0.78, 1, 1.05] if ar else [1, 1, 1]))
    sheets_.append(s)

    # ---- 2. the market today -------------------------------------------------------------------------
    s = Sheet(T(f"The typical US home is worth {compact(mk['us_value'], '$')}, and the calm average hides {mk['n_states_falling']} falling states",
                f"المنزل الأمريكي النموذجي يساوي {lt(compact(mk['us_value'], '$'))}، والمتوسط الهادئ يخفي {mk['n_states_falling']} ولاية في هبوط"),
              T(f"Zillow Home Value Index to {date_txt}: the middle third of the market, smoothed and seasonally adjusted.",
                f"مؤشر Zillow لقيم المنازل حتى {date_txt}: الثلث الأوسط من السوق، بعد التنعيم وإزالة أثر المواسم."))
    s.add(tiles([(compact(mk["us_value"], "$"), T("typical US home value", "قيمة المنزل الأمريكي النموذجي")),
                 (f"{mk['us_yoy']:+.1%}", T("in the last year", "في العام الأخير")),
                 (f"{mk['us_since_2019']:+.0%}", T("since the end of 2019", "منذ نهاية 2019")),
                 (f"{mk['us_peak_yoy']:+.0%}", T(f"peak yearly growth, {pd.Timestamp(mk['us_peak_yoy_date']).strftime('%b %Y')}", f"ذروة النمو السنوي، {lt(pd.Timestamp(mk['us_peak_yoy_date']).strftime('%m/%Y'))}")),
                 (f"${mk['us_rent']:,.0f}", T(f"typical monthly rent, {mk['us_rent_yoy']:+.1%} in a year", f"الإيجار الشهري النموذجي، {sg(mk['us_rent_yoy'])} في عام"))]))
    f_map = charts.state_map(states, mk)
    f_map.update_geos(bgcolor=sheets.BG, lakecolor=sheets.BG)
    f_map.update_traces(marker_line_color=sheets.BG, colorbar=dict(len=0.8, thickness=14, x=0.98))
    s.add(row(
        stack(chart(charts.us_value(us, path, fc), T("Value since 2000, with the 12-month forecast", "القيمة منذ عام 2000 مع توقّع 12 شهرًا"), h=fit(214, 6)),
              chart(charts.us_yoy(us, mk), T("Change on a year earlier", "التغيّر عن العام السابق"),
                    T(f"The only sustained fall: {mk['us_gfc_fall']:.0%} from peak to trough, 2007 to 2012.", f"الهبوط المتواصل الوحيد: {lt(format(mk['us_gfc_fall'], '.0%'))} من القمة إلى القاع، بين 2007 و2012."), h=fit(205, 6))),
        chart(f_map, T("One-year change by state", "التغيّر في عام حسب الولاية"),
              T(f"Rising in the Northeast and Midwest, falling mostly in the South and West. Strongest: {up_state.state} ({up_state.yoy:+.1%}). Weakest: {dn_state.state} ({dn_state.yoy:+.1%}).",
                f"ارتفاع في الشمال الشرقي والغرب الأوسط، وهبوط معظمه في الجنوب والغرب. الأقوى: {lt(up_state.state)} ({sg(up_state.yoy)}). الأضعف: {lt(dn_state.state)} ({sg(dn_state.yoy)})."), h=fit(432, 12)),
        widths=[0.8, 1.2]))
    sheets_.append(s)

    # ---- 3. a split market ---------------------------------------------------------------------------
    s = Sheet(T(f"{mk['n_falling']} of the {mk['n_metros']} largest metros are falling, and the boom towns fell furthest",
                f"{mk['n_falling']} من أكبر {mk['n_metros']} منطقة حضرية في هبوط، ومدن الطفرة هي الأكثر تراجعًا"),
              T(f"{mk['top_yoy']['metro']} is up {mk['top_yoy']['yoy']:+.1%} in a year while {mk['bottom_yoy']['metro']} is down {abs(mk['bottom_yoy']['yoy']):.1%}.",
                f"{lt(mk['top_yoy']['metro'])} مرتفعة {sg(mk['top_yoy']['yoy'])} في عام، بينما {lt(mk['bottom_yoy']['metro'])} منخفضة {abs(mk['bottom_yoy']['yoy']):.1%}."))
    f_rank = charts.metro_ranking(m, mk)
    f_rank.update_xaxes(range=[m.yoy.min() * 1.22, m.yoy.max() * 1.12])
    s.add(row(
        chart(f_rank, T("Ten fastest-rising and ten fastest-falling metros", "أسرع عشر مناطق صعودًا وأسرع عشر هبوطًا"),
              T("One-year change in typical home value, 100 largest metro areas.", "تغيّر قيمة المنزل النموذجي في عام، بين أكبر 100 منطقة حضرية."), h=592),
        stack(chart(charts.boom_vs_since(m, mk), T("Pandemic boom against the change since mid-2022", "طفرة الجائحة مقابل التغيّر منذ منتصف 2022"),
                    T("Each dot is a metro area. The bigger the boom, the weaker the aftermath.", "كل نقطة منطقة حضرية. كلما كانت الطفرة أكبر كان ما بعدها أضعف."), h=448, spread=722),
              natural(tiles([(f"{mk['boom_since_corr']:.2f}", T("rank correlation, boom against aftermath", "ارتباط الرتب بين الطفرة وما بعدها")),
                             (f"{mk['median_boom']:+.0%}", T("median metro rise, end-2019 to mid-2022", "ارتفاع المنطقة الوسيطة من نهاية 2019 إلى منتصف 2022")),
                             (f"{mk['n_below_2022_peak']}", T("metros more than 2% below their 2022 high", "منطقة أدنى من قمتها في 2022 بأكثر من 2%"))]))),
        widths=[1, 1]))
    sheets_.append(s)

    # ---- 4. price against rent -----------------------------------------------------------------------
    s = Sheet(T(f"A home costs {mk['ptr_max']['price_to_rent']:.0f} years of rent in {hi_m} and {mk['ptr_min']['price_to_rent']:.0f} in {lo_m}",
                f"ثمن المنزل يعادل إيجار {mk['ptr_max']['price_to_rent']:.0f} سنة في {lt(hi_m)} و{mk['ptr_min']['price_to_rent']:.0f} سنة في {lt(lo_m)}"),
              T("Price-to-rent ratio: the typical home value divided by twelve months of typical rent. A high ratio favours renting, a low one favours buying.",
                "نسبة السعر إلى الإيجار: قيمة المنزل النموذجي مقسومة على إيجار اثني عشر شهرًا. النسبة المرتفعة ترجّح الاستئجار، والمنخفضة ترجّح الشراء."))
    f_ptr = charts.price_to_rent(m, mk, k=10)
    f_ptr.layout.annotations[0].update(y=0.24)
    s.add(row(
        chart(f_ptr, T("Ten highest and ten lowest ratios", "أعلى عشر نسب وأدنى عشر"),
              T("Years of rent that buy the typical home, 100 largest metros.", "عدد سنوات الإيجار التي تعادل ثمن المنزل النموذجي، في أكبر 100 منطقة حضرية."), h=592, pad=True),
        stack(natural(tiles([(f"{mk['ptr_median']:.0f}", T("years of rent: the median metro", "سنة إيجار في المنطقة الوسيطة")),
                             (f"${mk['us_rent']:,.0f}", T("typical US rent a month", "الإيجار الأمريكي النموذجي شهريًا")),
                             (f"{mk['us_rent_yoy']:+.1%}", T(f"rent in a year; home values {mk['us_yoy']:+.1%}", f"الإيجار في عام، وقيم المنازل {sg(mk['us_yoy'])}"))])),
              chart(rent_vs_price(), T("Rent against home value, metro by metro", "الإيجار مقابل قيمة المنزل في كل منطقة"),
                    T("Both axes on a log scale. Metros above the solid line cost more years of rent than the median.",
                      "المحوران بمقياس لوغاريتمي. المناطق فوق الخط المتصل يعادل ثمن المنزل فيها سنوات إيجار أكثر من الوسيط."), h=448, spread=722)),
        widths=[1, 1]))
    sheets_.append(s)

    # ---- 5. forecast accuracy ------------------------------------------------------------------------
    s = Sheet(T(f"A year ahead the best model misses by {pct(fc['mape_12'][best])}; assuming no change misses by {pct(fc['mape_12']['No change'])}",
                f"بعد عام يخطئ أفضل نموذج بمتوسط {pct(fc['mape_12'][best])}، وافتراض عدم التغيّر يخطئ بـ{pct(fc['mape_12']['No change'])}"),
              T(f"{n_models} simple models were scored on the past before any forecast was quoted. Every test forecast used earlier data only.",
                f"قُيّمت {n_models} نماذج بسيطة على بيانات الماضي قبل الاستشهاد بأي توقّع. وكل توقّع تجريبي استخدم البيانات السابقة له فقط."))
    s.add(pipeline([
        (T("Pick a start date", "اختيار تاريخ بداية"), T(f"{fc['n_origins']} dates, twice a year, {y0} to {y1}", f"{fc['n_origins']} تاريخًا، مرتين في العام، من {y0} إلى {y1}")),
        (T("Hide the future", "حجب المستقبل"), T("the model sees data up to that month only", "النموذج يرى البيانات حتى ذلك الشهر فقط")),
        (T("Forecast", "التوقّع"), T(f"{', '.join(str(h) for h in horizons[:-1])} and {horizons[-1]} months ahead, {fc['n_series']} series", f"بعد {' و'.join(str(h) for h in horizons)} شهرًا، في {fc['n_series']} سلسلة")),
        (T("Compare", "المقارنة"), T("against what actually happened", "مع ما حدث فعلًا")),
        (T("Score", "التقييم"), T(f"{fc['n_forecasts']:,} forecasts, average miss per model", f"{fc['n_forecasts']:,} توقّعًا، ومتوسط خطأ كل نموذج"), "aqua"),
    ], label=T("How the test works", "كيف يجري الاختبار")))
    s.add(chips([(charts.MODEL_COLOR[k], charts.MODEL_AR[k] if ar else k) for k in charts.MODEL_COLOR]))
    f_era = charts.forecast_eras(eras)
    era_ticks = [style.rtl(charts.ERA_AR[e].replace(": ", ":<br>")) if ar else e.replace(": ", ":<br>") for e in charts.ERAS]
    f_era.for_each_trace(lambda t: t.update(x=era_ticks))
    f_era.update_xaxes(tickangle=0)
    s.add(row(
        chart(charts.forecast_horizon(scores), T("Average miss by how far ahead", "متوسط الخطأ بحسب بُعد التوقّع"),
              T(f"The damped-trend model is {pct(fc['best_vs_nochange'], 0)} closer than no change at 12 months.", f"نموذج الاتجاه المتخامد أدقّ بـ{pct(fc['best_vs_nochange'], 0)} من افتراض عدم التغيّر عند 12 شهرًا."), h=398, legend="off"),
        chart(f_era, T("The same test, split by period", "الاختبار نفسه مقسّمًا حسب الفترة"),
              T(f"No model saw the {era_turn.split(':')[0]} swing coming: the best still missed by {pct(fc['era_best'][era_turn])}.", f"لم يتوقّع أي نموذج تقلّب 2020 إلى 2022: حتى أفضلها أخطأ بـ{pct(fc['era_best'][era_turn])}."), h=398, legend="off"),
        stack(*[sheets.stat(v, t, tone) for v, t, tone in (
            (pct(fc["mape_by_h_best"][str(horizons[0])]), T(f"best model's miss at {horizons[0]} months", f"خطأ أفضل نموذج بعد {horizons[0]} أشهر"), "blue"),
            (pct(fc["mape_12"][best]), T("best model's miss at 12 months", "خطأ أفضل نموذج بعد 12 شهرًا"), "blue"),
            (pct(fc["mape_12"]["No change"]), T("miss at 12 months if no change is assumed", "الخطأ بعد 12 شهرًا عند افتراض عدم التغيّر"), ""),
            (pct(fc["worst_miss"]["ape"], 0), T(f"its worst single miss on the US index (forecast made {pd.Timestamp(fc['worst_miss']['origin']).strftime('%b %Y')})", f"أسوأ خطأ منفرد له في المؤشر الأمريكي (توقّع صدر في {lt(pd.Timestamp(fc['worst_miss']['origin']).strftime('%m/%Y'))})"), "warn"))], gap=14),
        widths=[1.15, 1.25, 0.72]))
    sheets_.append(s)

    # ---- 6. the forecast for next year -----------------------------------------------------------------
    s = Sheet(T(f"The forecast for the next year is flat: {fc['us_growth']:+.1%}, likely between {fc['us_lo']:+.1%} and {fc['us_hi']:+.1%}",
                f"التوقّع للعام القادم شبه ثابت: {sg(fc['us_growth'])}، والأرجح بين {sg(fc['us_lo'])} و{sg(fc['us_hi'])}"),
              T("The range is not a guess: it is how far past forecasts from this model actually landed from the outcome, 8 times out of 10.",
                "النطاق ليس تخمينًا: هو مقدار ابتعاد التوقّعات السابقة لهذا النموذج عمّا حدث فعلًا، في 8 حالات من كل 10."))
    f_metro = charts.metro_forecast(nxt, m, top=20)
    s.add(row(
        stack(chart(us_zoom(), T("US typical home value and the next 12 months", "قيمة المنزل الأمريكي النموذجي والأشهر الـ12 القادمة"),
                    T(f"From {compact(fc['us_now'], '$')} today to {compact(fc['us_forecast'], '$')} a year from now.", f"من {lt(compact(fc['us_now'], '$'))} اليوم إلى {lt(compact(fc['us_forecast'], '$'))} بعد عام."), h=252),
              chart(charts.us_backtest(us, bt, best), T("How the same model did before", "كيف كان أداء النموذج نفسه من قبل"),
                    T(f"Each dot is a forecast made a year earlier. Close in steady years, up to {worst_bt:.0%} off around the 2021 to 2023 swing.",
                      f"كل نقطة توقّع صدر قبل عام. قريب في السنوات المستقرة، ويبتعد حتى {worst_bt:.0%} حول تقلّب 2021 إلى 2023."), h=252)),
        chart(f_metro, T("Forecast for the 20 largest metros, with the 80% range", "توقّعات أكبر 20 منطقة حضرية مع نطاق 80%"),
              T(f"Across the {mk['n_metros']} largest metros: {fc['n_metros_up']} forecast to rise, {fc['n_metros_down']} to fall. Strongest {fc['top_growth']['region']} ({fc['top_growth']['growth']:+.1%}), weakest {fc['bottom_growth']['region']} ({fc['bottom_growth']['growth']:+.1%}).",
                f"في أكبر {mk['n_metros']} منطقة: {fc['n_metros_up']} يُتوقّع ارتفاعها و{fc['n_metros_down']} هبوطها. الأقوى {lt(fc['top_growth']['region'])} ({sg(fc['top_growth']['growth'])})، والأضعف {lt(fc['bottom_growth']['region'])} ({sg(fc['bottom_growth']['growth'])})."), h=585, pad=True),
        widths=[1, 1]))
    sheets_.append(s)

    # ---- 7. markets leaving the pack -----------------------------------------------------------------
    s = Sheet(T(f"{ma['n_metros_ever']} metros have left the pack at some point; none of them does today",
                f"{ma['n_metros_ever']} منطقة حضرية ابتعدت عن البقية في وقت ما، ولا واحدة منها تفعل ذلك اليوم"),
              T(f"Most often flagged: {', '.join(city(x['metro']) for x in ma['most_flagged'][:3])} ({', '.join(str(x['months']) for x in ma['most_flagged'][:3])} months).",
                f"الأكثر رصدًا: {lt(', '.join(city(x['metro']) for x in ma['most_flagged'][:3]))} ({lt(', '.join(str(x['months']) for x in ma['most_flagged'][:3]))} شهرًا على الترتيب)."))
    s.add(pipeline([
        (T("Each month", "في كل شهر"), T(f"yearly growth of the {mk['n_metros']} largest metros", f"النمو السنوي لأكبر {mk['n_metros']} منطقة حضرية")),
        (T("Find the middle", "تحديد الوسط"), T("the median metro and the typical spread around it", "المنطقة الوسيطة والتشتّت المعتاد حولها")),
        (T("Measure distance", "قياس البعد"), T("robust z-score: outliers do not bend the ruler", "درجة معيارية حصينة: القيم المتطرفة لا تحرّف المسطرة")),
        (T("Flag beyond 3", "رصد ما يتجاوز 3"), T("far above or far below the pack", "أعلى كثيرًا من البقية أو أدنى كثيرًا")),
        (T("Result", "النتيجة"), T(f"{ma['n_flags']:,} flags in {ma['n_metro_months']:,} metro-months ({pct(ma['flag_rate'])})", f"{ma['n_flags']:,} حالة رصد في {ma['n_metro_months']:,} شهر-منطقة ({pct(ma['flag_rate'])})"), "aqua"),
    ], label=T("How a market gets flagged", "كيف تُرصد السوق")))
    f_flags = charts.flags_over_time(dist, ma)
    f_flags.update_yaxes(title_text="")
    s.add(row(
        chart(charts.yoy_fan(dist, hist, top3), T("Yearly growth: the pack and the three most-flagged metros", "النمو السنوي: عموم المناطق والمناطق الثلاث الأكثر رصدًا"),
              T("The same few metros overshoot in every cycle, on the way up and on the way down.", "المناطق القليلة نفسها تتجاوز البقية في كل دورة، صعودًا وهبوطًا."), h=432, legend="below"),
        stack(chart(f_flags, T("Metros flagged in an average month, by year", "عدد المناطق المرصودة في شهر متوسط، حسب السنة"), h=205),
              chart(charts.market_now(now), T("Today: every metro inside the normal range", "اليوم: كل المناطق داخل النطاق الطبيعي"),
                    T("One dot per metro. The shaded zone is within 3 robust standard deviations.", "نقطة لكل منطقة. المساحة المظلّلة ضمن 3 انحرافات معيارية حصينة."), h=200)),
        widths=[1.15, 1]))
    sheets_.append(s)

    # ---- 8. sales that do not fit --------------------------------------------------------------------
    s = Sheet(T(f"{sa['n_flags']} of {sa['n']:,} sales are far from their expected price, and {pct(sa['non_normal_among_flags'], 0)} are unusual deals",
                f"{sa['n_flags']} صفقة من {sa['n']:,} بعيدة عن سعرها المتوقع، و{pct(sa['non_normal_among_flags'], 0)} منها صفقات غير اعتيادية"),
              T(f"Ames, Iowa, {am['years'][0]} to {am['years'][1]}. Each house is priced from its own features by a model that never saw it; the sale type was never shown to the model.",
                f"مدينة Ames بولاية Iowa، من {am['years'][0]} إلى {am['years'][1]}. يُسعَّر كل منزل من مواصفاته بنموذج لم يره من قبل، ونوع البيع لم يُعرض على النموذج قط."))
    f_res = charts.ames_residuals(a)
    f_res.update_yaxes(title_text="", tickvals=[1, 10, 100, 1000])
    s.add(row(
        chart(charts.ames_scatter(a, sa), T("Actual sale price against the expected price", "سعر البيع الفعلي مقابل السعر المتوقع"),
              T(f"The model explains {pct(sa['model_r2_oof'], 0)} of price variation. {sa['n_low']} flagged sales sold too cheaply, {sa['n_high']} too dearly.",
                f"يفسّر النموذج {pct(sa['model_r2_oof'], 0)} من تفاوت الأسعار. {sa['n_low']} صفقة مرصودة بيعت بأرخص من المتوقع و{sa['n_high']} بأغلى."), h=fit(548, 8), legend="below"),
        stack(natural(tiles([(pct(sa["non_normal_among_flags"], 0), T("of flagged sales are non-standard deals", "من الصفقات المرصودة غير اعتيادية")),
                             (pct(sa["non_normal_base"], 0), T("of all sales are non-standard", "من كل الصفقات غير اعتيادية")),
                             (f"{sa['lift']:.1f}x", T("the base rate: not chance", "ضعف النسبة العامة: ليست مصادفة")),
                             (pct(sa["iso_non_normal"], 0), T("for a general Isolation Forest", "لخوارزمية Isolation Forest العامة"))], accent=(0,))),
              chart(charts.ames_conditions(a, sa), T("Share of sales flagged, by recorded sale type", "نسبة الصفقات المرصودة حسب نوع البيع المسجَّل"), h=fit(232, 4), pad=True),
              chart(f_res, T("Gap between sale price and expected price (number of sales, log scale)", "الفارق بين سعر البيع والسعر المتوقع (عدد الصفقات، مقياس لوغاريتمي)"),
                    T("The left tail is the long one: bargains are more common than overpayments.", "الطرف الأيسر هو الأطول: الصفقات الرخيصة أكثر شيوعًا من المبالغة في الدفع."), h=fit(165, 4))),
        widths=[1, 1]))
    sheets_.append(s)

    # ---- 9. what a fireplace is worth ------------------------------------------------------------------
    s = Sheet(T(f"Houses with a fireplace sell for {pct(fp['naive_pct'], 0)} more; the fireplace itself adds about {pct(fp['dr_pct'], 0)}",
                f"المنازل التي فيها مدفأة تُباع بسعر أعلى {pct(fp['naive_pct'], 0)}، والمدفأة نفسها تضيف نحو {pct(fp['dr_pct'], 0)} فقط"),
              T(f"{fp['n']:,} normal sales in Ames. Nobody handed out fireplaces at random, so the two groups must be made comparable before they are compared.",
                f"{fp['n']:,} صفقة عادية في Ames. لم يوزّع أحد المدافئ عشوائيًا، فلا بد من جعل المجموعتين قابلتين للمقارنة قبل مقارنتهما."))
    f_est = charts.fireplace_estimates(est, fp)
    f_est.update_xaxes(title_text=L("Price difference vs no fireplace (95% interval)", "فرق السعر عن المنازل التي بلا مدفأة (مجال 95%)"))
    s.add(row(
        chart(charts.fireplace_prices(rd("fireplace_groups")), T("1 · The raw gap", "1 · الفجوة الخام"),
              T(f"Average sale price {compact(fp['mean_with'], '$')} with a fireplace, {compact(fp['mean_without'], '$')} without: {compact(fp['naive_diff'], '$')} apart.",
                f"متوسط السعر {lt(compact(fp['mean_with'], '$'))} مع مدفأة و{lt(compact(fp['mean_without'], '$'))} بلا مدفأة: الفرق {lt(compact(fp['naive_diff'], '$'))}."), h=425),
        chart(charts.fireplace_balance(bal, fp), T("2 · Make the groups alike", "2 · جعل المجموعتين متشابهتين"),
              T("Grey: all houses. Blue: after pairing each fireplace house with a similar house without one.", "الرمادي: كل المنازل. الأزرق: بعد اقتران كل منزل فيه مدفأة بمنزل مشابه بلا مدفأة."), h=425),
        chart(f_est, T("3 · Four estimates of the premium", "3 · أربعة تقديرات للعلاوة"),
              T("The three careful methods agree with each other, not with the raw comparison.", "الطرق الثلاث الدقيقة تتفق فيما بينها، ولا تتفق مع المقارنة الخام."), h=425, pad=True),
        widths=[0.9, 1, 1.1]))
    s.add(tiles([(f"{fp['naive_pct']:+.0%}", T("raw comparison of averages", "مقارنة خام للمتوسطات")),
                 (f"{fp['n_matched']:,}", T(f"of {fp['n_with']:,} fireplace houses found a match ({pct(fp['matched_share'], 0)})", f"من {fp['n_with']:,} منزلًا فيه مدفأة وجد نظيرًا ({pct(fp['matched_share'], 0)})")),
                 (f"{fp['max_smd_before']:.2f} → {fp['max_smd_after']:.2f}", T("largest gap between the groups, before and after", "أكبر فجوة بين المجموعتين: قبل المطابقة ثم بعدها")),
                 (f"{fp['match_pct']:+.1%}", T(f"matched pairs: about {compact(fp['match_dollars'], '$')} a house", f"بالأزواج المتشابهة: نحو {lt(compact(fp['match_dollars'], '$'))} للمنزل")),
                 (f"{fp['dr_pct']:+.1%}", T("matching plus regression", "المطابقة مع الانحدار"))], accent=(4,)))
    sheets_.append(s)

    # ---- 10. conclusions -----------------------------------------------------------------------------
    s = Sheet(T("What this gives a client: four answers, each with its limits stated", "ما الذي يحصل عليه العميل: أربع إجابات، مع ذكر حدود كل منها"),
              T("The same steps apply to any property, listing or pricing data: a market view, a tested forecast, a short list of exceptions and a fair price for a feature.",
                "الخطوات نفسها تصلح لأي بيانات عقارات أو إعلانات أو تسعير: صورة للسوق، وتوقّع مُختبَر، وقائمة قصيرة بالاستثناءات، وسعر منصف لميزة."))
    ratio = fp["naive_pct"] / fp["match_pct"]
    s.add(natural(row(
        card(T("A market view", "صورة للسوق"), [
            T(f"{mk['n_falling']} of {mk['n_metros']} metros and {mk['n_states_falling']} states are falling", f"{mk['n_falling']} من {mk['n_metros']} منطقة و{mk['n_states_falling']} ولاية في هبوط"),
            T(f"From {sg(mk['top_yoy']['yoy'])} in {city(mk['top_yoy']['metro'])} to {sg(mk['bottom_yoy']['yoy'])} in {city(mk['bottom_yoy']['metro'])}", f"من {sg(mk['top_yoy']['yoy'])} في {lt(city(mk['top_yoy']['metro']))} إلى {sg(mk['bottom_yoy']['yoy'])} في {lt(city(mk['bottom_yoy']['metro']))}"),
            T("Shows the spread behind the average", "تُظهر التفاوت خلف المتوسط")],
            text=big(f"{mk['us_yoy']:+.1%}", T("US home values in a year: a calm average", "قيم المنازل الأمريكية في عام: متوسط هادئ"))),
        card(T("A tested forecast", "توقّع مُختبَر"), [
            T(f"{pct(fc['mape_12']['No change'])} for assuming no change", f"{pct(fc['mape_12']['No change'])} عند افتراض عدم التغيّر"),
            T(f"{fc['n_forecasts']:,} past forecasts scored before quoting one", f"{fc['n_forecasts']:,} توقّعًا سابقًا جرى تقييمه قبل الاستشهاد بأي توقّع"),
            T(f"Next year: {sg(fc['us_growth'])}, likely {sg(fc['us_lo'])} to {sg(fc['us_hi'])}", f"العام القادم: {sg(fc['us_growth'])}، والأرجح من {sg(fc['us_lo'])} إلى {sg(fc['us_hi'])}")],
            text=big(pct(fc["mape_12"][best]), T("average miss a year ahead", "متوسط الخطأ بعد عام"))),
        card(T("A short list of exceptions", "قائمة قصيرة بالاستثناءات"), [
            T(f"{pct(sa['non_normal_among_flags'], 0)} are non-standard deals, {sa['lift']:.1f}x the base rate", f"{pct(sa['non_normal_among_flags'], 0)} منها غير اعتيادية، أي {sa['lift']:.1f} أضعاف النسبة العامة"),
            T(f"{sa['n_low']} sold far too cheaply", f"{sa['n_low']} بيعت بأرخص كثيرًا من المتوقع"),
            T(f"{ma['n_metros_ever']} metros flagged over the years, none today", f"{ma['n_metros_ever']} منطقة رُصدت عبر السنين، ولا واحدة اليوم")],
            text=big(T(f"{sa['n_flags']} of {sa['n']:,}", f"{sa['n_flags']} / {sa['n']:,}"), T("sales worth a second look", "صفقة تستحق نظرة ثانية"))),
        card(T("A fair price for a feature", "سعر منصف لميزة"), [
            T(f"The raw comparison said {sg(fp['naive_pct'], 0)}", f"المقارنة الخام قالت {sg(fp['naive_pct'], 0)}"),
            T(f"Careful methods: {sg(fp['reg_pct'])} to {sg(fp['match_pct'])}, about {compact(fp['match_dollars'], '$')} a house", f"الطرق الدقيقة: من {sg(fp['reg_pct'])} إلى {sg(fp['match_pct'])}، أي نحو {lt(compact(fp['match_dollars'], '$'))} للمنزل"),
            T(f"The naive answer was about {ratio:.0f} times too large", f"الإجابة المباشرة كانت أكبر بنحو {ratio:.0f} مرات")],
            text=big(f"{fp['dr_pct']:+.1%}", T("what a fireplace adds, like for like", "ما تضيفه المدفأة بين منازل متشابهة"))),
    )))
    s.add(pipeline([
        (T("Your data", "بياناتك"), T("listings, sales, prices", "إعلانات أو مبيعات أو أسعار"), "grey"),
        (T("Describe", "الوصف"), T("the average and the spread behind it", "المتوسط والتفاوت خلفه")),
        (T("Forecast and test", "التوقّع واختباره"), T("with a range taken from past errors", "بنطاق مأخوذ من أخطاء الماضي")),
        (T("Flag exceptions", "رصد الاستثناءات"), T("markets or deals out of line", "أسواق أو صفقات خارجة عن المألوف")),
        (T("Compare fairly", "المقارنة المنصفة"), T("what one change is really worth", "القيمة الحقيقية لتغيير واحد")),
        (T("Deliver", "التسليم"), T("dashboard, report, code", "لوحة معلومات وتقرير وكود"), "aqua"),
    ]))
    s.add(row(
        card(T("Honest limits", "حدود يجب ذكرها"), [
            T(f"Forecasts miss turning points: the best model was {pct(fc['era_best'][era_turn])} off in {era_turn.split(':')[0]}", f"التوقّع لا يرى نقاط التحوّل: أفضل نموذج أخطأ بـ{pct(fc['era_best'][era_turn])} في 2020 إلى 2022"),
            T("The index is smoothed and later revised, so turning points show late", "المؤشر منعَّم ويُراجَع لاحقًا، فنقاط التحوّل تظهر متأخرة"),
            T(f"Ames is one city, {am['years'][0]} to {am['years'][1]}: the fireplace figure shows the method", f"Ames مدينة واحدة، من {am['years'][0]} إلى {am['years'][1]}: رقم المدفأة يوضّح الطريقة لا سعر اليوم"),
            T("Matching only balances the features the data records", "المطابقة توازن المواصفات المسجَّلة في البيانات فقط")], tone="warn"),
        card(T("Questions this answers elsewhere", "أسئلة تجيب عنها الطرق نفسها"), [
            T("Listings or transactions: which prices are out of line, and why", "إعلانات أو صفقات: أي الأسعار خارجة عن المألوف، ولماذا"),
            T("Sales or demand: a forecast that states how wrong it has been", "مبيعات أو طلب: توقّع يذكر مقدار خطئه في الماضي"),
            T("\"Customers with X spend more\": how much of that is X itself", "«العملاء الذين لديهم كذا ينفقون أكثر»: كم من ذلك يعود إلى «كذا» نفسه"),
            T("Any with-or-without question where an experiment is not possible", "أي سؤال «مع أو بدون» لا يمكن إجراء تجربة له")], tone="good"),
        widths=[1, 1]))
    sheets_.append(s)

    footer = T(f"Housing Market Analytics  ·  Zillow home values and rents to {date_txt}  ·  Ames, Iowa house sales {am['years'][0]} to {am['years'][1]}",
               f"تحليلات سوق الإسكان  ·  قيم المنازل والإيجارات من Zillow حتى {date_txt}  ·  صفقات بيع المنازل في Ames بولاية Iowa من {am['years'][0]} إلى {am['years'][1]}")
    sheets.render(sheets_, ROOT / "showcase" / ("ar" if ar else "en"), NAMES, footer)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build the showcase sheets.")
    ap.add_argument("--lang", choices=["en", "ar"], default="en")
    build(ap.parse_args().lang)
