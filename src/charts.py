"""Every figure of the housing study, as Plotly figures used by both the dashboard and the PDF.

Chart text is English by default and Arabic when style.LANG is "ar" (python src/report.py --lang ar).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

import style
from style import (AQUA, AXIS, BLUE, GRID, INK, INK2, MUTED, ORANGE, RED, SERIES, SURFACE, L, band, compact, pct, rgba, titled)

MODEL_COLOR = {"No change": MUTED, "Last year's growth continues": ORANGE, "Half of last year's growth": AQUA,
               "Damped-trend smoothing (ETS)": BLUE}
DIV = [[0, "#b32627"], [0.25, "#ec4647"], [0.5, "#efefef"], [0.75, "#519ced"], [1, "#1757ac"]]
ERAS = ["2012 to 2019: steady years", "2020 to 2022: boom and turn", "2023 onward"]

# ---- Arabic wording for values that come from the data (keys are the English data values) ----
MODEL_AR = {"No change": "بلا تغيير", "Last year's growth continues": "استمرار نمو العام الماضي",
            "Half of last year's growth": "نصف نمو العام الماضي", "Damped-trend smoothing (ETS)": "تمهيد باتجاه متخامد (ETS)"}
ERA_AR = {"2012 to 2019: steady years": "2012 إلى 2019: سنوات مستقرة", "2020 to 2022: boom and turn": "2020 إلى 2022: طفرة ثم انعطاف",
          "2023 onward": "2023 وما بعدها"}
CONDITION_EN = {"Normal": "Normal sale", "Partial": "New home, not finished at assessment", "Abnorml": "Foreclosure or short sale",
                "Family": "Sale between family members", "Alloca": "Allocation (two linked deeds)", "AdjLand": "Purchase of adjoining land"}
CONDITION_AR = {"Normal": "بيع عادي", "Partial": "منزل جديد لم يكتمل عند التقييم", "Abnorml": "حجز رهن أو بيع اضطراري",
                "Family": "بيع بين أفراد الأسرة", "Alloca": "تخصيص (صكّان مرتبطان)", "AdjLand": "شراء أرض مجاورة"}
FLAG_KIND_AR = {"Sold far below expected": "بيع بأقل كثيرًا من المتوقع", "Sold far above expected": "بيع بأعلى كثيرًا من المتوقع"}
METHOD_AR = {"Simple comparison of averages": "مقارنة بسيطة للمتوسطات", "Regression on house features": "انحدار على مواصفات المنزل",
             "Matched pairs of similar houses": "أزواج من منازل متشابهة", "Matched pairs plus regression": "أزواج متشابهة مع انحدار"}
FEATURE_AR = {"Living area": "مساحة المعيشة", "Overall quality": "الجودة العامة", "Condition": "الحالة", "Age at sale": "العمر عند البيع",
              "Basement area": "مساحة القبو", "Garage size": "حجم المرآب", "Bathrooms": "الحمّامات", "Lot size": "مساحة الأرض"}


def is_ar() -> bool:
    return style.LANG == "ar"


def tr(value, table: dict) -> str:
    """Arabic wording of a data value when the charts are drawn in Arabic; the value itself otherwise."""
    return style.rtl(table[value]) if is_ar() and value in table else value


def n(text: str) -> str:
    """Keep a signed number or a Latin token left-to-right inside an Arabic chart string (no spaces inside)."""
    return f"{chr(0x2066)}{text}{chr(0x2069)}" if is_ar() else text


def _label_gap(fig: go.Figure) -> None:
    """Arabic category labels sit flush against the axis; give them a little room."""
    if is_ar():
        fig.update_yaxes(ticksuffix="  ")


def _year_axis(fig: go.Figure, fmt: str = "%Y") -> None:
    """Date axes print English month names; in Arabic use numbers only."""
    if is_ar():
        fig.update_xaxes(tickformat=fmt)


def us_value(us: pd.DataFrame, path: pd.DataFrame, fc: dict) -> go.Figure:
    fig = go.Figure()
    band(fig, path.date, path.lo, path.hi, BLUE, name=L("80% range", "نطاق 80%"))
    fig.add_trace(go.Scatter(x=us.date, y=us.value, mode="lines", name=L("Typical US home value", "قيمة المنزل الأمريكي النموذجي"), line=dict(color=INK, width=2),
                             hovertemplate="$%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=path.date, y=path.forecast, mode="lines", name=L("12-month forecast", "توقّع 12 شهرًا"), line=dict(color=BLUE, width=2.4),
                             hovertemplate="forecast $%{y:,.0f}<extra></extra>"))
    fig.update_yaxes(tickprefix="$", tickformat="~s", title=L("Zillow Home Value Index", "مؤشر Zillow لقيم المنازل"))
    fig.update_layout(hovermode="x unified")
    _year_axis(fig)
    return titled(fig, L(f"The typical US home is worth {compact(fc['us_now'], '$')}; the forecast for a year from now is flat ({fc['us_growth']:+.1%})",
                         f"المنزل الأمريكي النموذجي يساوي {n(compact(fc['us_now'], '$'))}، والتوقّع بعد عام شبه ثابت ({n(format(fc['us_growth'], '+.1%'))})"),
                  L(f"Seasonally adjusted, middle price tier. 80% range for the forecast: {fc['us_lo']:+.1%} to {fc['us_hi']:+.1%}.",
                    f"معدّل موسميًا، الشريحة السعرية الوسطى. نطاق 80% للتوقّع: من {n(format(fc['us_lo'], '+.1%'))} إلى {n(format(fc['us_hi'], '+.1%'))}."), 380)


def us_yoy(us: pd.DataFrame, mk: dict) -> go.Figure:
    u = us.dropna(subset=["yoy"])
    fig = go.Figure(go.Bar(x=u.date, y=u.yoy, marker=dict(color=np.where(u.yoy >= 0, BLUE, RED).tolist(), cornerradius=0, line=dict(width=0)),
                           hovertemplate="%{x|%b %Y}: %{y:+.1%}<extra></extra>"))
    fig.update_layout(bargap=0.15)
    fig.update_yaxes(tickformat="+.0%", title=L("Change on a year earlier", "التغيّر عن العام السابق"))
    _year_axis(fig)
    peak = pd.Timestamp(mk['us_peak_yoy_date'])
    return titled(fig, L(f"Growth has cooled to {mk['us_yoy']:+.1%} a year, from a peak of {mk['us_peak_yoy']:+.0%} in {peak.strftime('%B %Y')}",
                         f"هدأ النمو إلى {n(format(mk['us_yoy'], '+.1%'))} سنويًا، بعد ذروة بلغت {n(format(mk['us_peak_yoy'], '+.0%'))} في {n(peak.strftime('%m/%Y'))}"),
                  L(f"Year-on-year change in the US index. The only sustained falls came in 2007 to 2012 ({mk['us_gfc_fall']:.0%} peak to trough).",
                    f"التغيّر السنوي في المؤشر الأمريكي. الهبوط المتواصل الوحيد كان بين 2007 و2012 ({n(format(mk['us_gfc_fall'], '.0%'))} من القمة إلى القاع)."), 320)


def state_map(states: pd.DataFrame, mk: dict) -> go.Figure:
    s = states.dropna(subset=["code"])
    lim = float(np.abs(s.yoy).max())
    fig = go.Figure(go.Choropleth(locations=s.code, z=s.yoy, locationmode="USA-states", colorscale=DIV, zmin=-lim, zmax=lim,
                                  marker_line_color=SURFACE, marker_line_width=1.2, customdata=np.stack([s.state, s.value], axis=1),
                                  colorbar=dict(title=L("1-year change", "التغيّر في عام"), tickformat="+.0%", thickness=10, len=0.7, outlinewidth=0),
                                  hovertemplate="<b>%{customdata[0]}</b><br>%{z:+.1%} in a year<br>typical home $%{customdata[1]:,.0f}<extra></extra>"))
    fig.update_geos(scope="usa", bgcolor=SURFACE, lakecolor=SURFACE, showlakes=False)
    fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), geo=dict(projection_type="albers usa"))
    up = s.sort_values("yoy").iloc[-1]; dn = s.sort_values("yoy").iloc[0]
    return titled(fig, L(f"Values are rising in the Northeast and Midwest and falling in {mk['n_states_falling']} states, mostly in the South and West",
                         f"القيم ترتفع في الشمال الشرقي والغرب الأوسط وتهبط في {mk['n_states_falling']} ولاية، معظمها في الجنوب والغرب"),
                  L(f"One-year change in typical home value by state. Strongest: {up.state} ({up.yoy:+.1%}). Weakest: {dn.state} ({dn.yoy:+.1%}).",
                    f"تغيّر قيمة المنزل النموذجي في عام حسب الولاية. الأقوى: {up.state} ({n(format(up.yoy, '+.1%'))}). الأضعف: {dn.state} ({n(format(dn.yoy, '+.1%'))})."), 430)


def metro_ranking(m: pd.DataFrame, mk: dict, k: int = 10) -> go.Figure:
    s = m.sort_values("yoy")
    pick = pd.concat([s.head(k), s.tail(k)])
    fig = go.Figure(go.Bar(y=pick.metro, x=pick.yoy, orientation="h", marker=dict(color=np.where(pick.yoy >= 0, BLUE, RED).tolist()), width=0.55,
                           text=[f"{v:+.1%}" for v in pick.yoy], textposition="outside", textfont=dict(color=INK, size=11), cliponaxis=False,
                           customdata=pick.value, hovertemplate="%{y}: %{x:+.1%}<br>typical home $%{customdata:,.0f}<extra></extra>"))
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    fig.update_xaxes(tickformat="+.0%", showgrid=True, title=L("1-year change in typical home value", "تغيّر قيمة المنزل النموذجي في عام"))
    fig.update_yaxes(showgrid=False, tickfont=dict(size=11))
    return titled(fig, L(f"{mk['n_falling']} of the {mk['n_metros']} largest metros are cheaper than a year ago",
                         f"{mk['n_falling']} من أكبر {mk['n_metros']} منطقة حضرية أرخص مما كانت قبل عام"),
                  L("The ten fastest-rising and ten fastest-falling of the 100 largest metro areas.",
                    "أسرع عشر مناطق صعودًا وأسرع عشر هبوطًا بين أكبر 100 منطقة حضرية."), 540)


def boom_vs_since(m: pd.DataFrame, mk: dict) -> go.Figure:
    slope, intercept = np.polyfit(m.boom, m.since, 1)
    xs = np.array([m.boom.min(), m.boom.max()])
    lab = m[(m.boom > m.boom.quantile(0.93)) | (m.since < m.since.quantile(0.05)) | (m.since > m.since.quantile(0.96))]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=intercept + slope * xs, mode="lines", line=dict(color=AXIS, width=1.5), name=L("Trend", "الاتجاه"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=m.boom, y=m.since, mode="markers", name=L("Metro area", "منطقة حضرية"), marker=dict(size=9, color=rgba(BLUE, 0.7)),
                             customdata=m.metro, hovertemplate="<b>%{customdata}</b><br>2020 to mid-2022: %{x:+.0%}<br>since: %{y:+.0%}<extra></extra>"))
    fig.add_trace(go.Scatter(x=lab.boom, y=lab.since, mode="text", text=[t.split(",")[0] for t in lab.metro], textposition="top center",
                             textfont=dict(size=10.5, color=INK), showlegend=False, hoverinfo="skip"))
    fig.add_hline(y=0, line=dict(color=INK, width=1))
    fig.update_xaxes(tickformat="+.0%", title=L("Rise from December 2019 to June 2022", "الارتفاع من 12/2019 إلى 06/2022"), showgrid=True)
    fig.update_yaxes(tickformat="+.0%", title=L("Change from June 2022 to now", "التغيّر من 06/2022 إلى الآن"))
    fig.update_layout(showlegend=False)
    return titled(fig, L("The metros that boomed hardest in the pandemic have given back the most since",
                         "المناطق التي شهدت أقوى طفرة في فترة الجائحة هي التي تراجعت أكثر بعدها"),
                  L(f"Each point is one of the 100 largest metros. Rank correlation {mk['boom_since_corr']:.2f}: a bigger boom goes with a weaker aftermath.",
                    f"كل نقطة واحدة من أكبر 100 منطقة حضرية. ارتباط الرتب {n(format(mk['boom_since_corr'], '.2f'))}: كلما كانت الطفرة أكبر كان ما بعدها أضعف."), 440)


def price_to_rent(m: pd.DataFrame, mk: dict, k: int = 8) -> go.Figure:
    s = m.dropna(subset=["price_to_rent"]).sort_values("price_to_rent")
    pick = pd.concat([s.head(k), s.tail(k)])
    fig = go.Figure(go.Bar(y=pick.metro, x=pick.price_to_rent, orientation="h", marker=dict(color=BLUE), width=0.55,
                           text=[L(f"{v:.0f} years", f"{v:.0f} سنة") for v in pick.price_to_rent], textposition="outside", textfont=dict(color=INK, size=11),
                           customdata=np.stack([pick.value, pick.rent], axis=1),
                           hovertemplate="%{y}<br>home $%{customdata[0]:,.0f}, rent $%{customdata[1]:,.0f} a month<extra></extra>"))
    fig.add_vline(x=mk["ptr_median"], line=dict(color=INK2, width=1))
    fig.add_annotation(x=mk["ptr_median"], y=1, yref="paper", text=L(f" median {mk['ptr_median']:.0f}", f" الوسيط {mk['ptr_median']:.0f}"), showarrow=False, xanchor="left",
                       font=dict(size=11, color=INK2))
    fig.update_xaxes(title=L("Home value divided by a year of rent", "قيمة المنزل مقسومة على إيجار سنة"), showgrid=True, range=[0, pick.price_to_rent.max() * 1.15])
    fig.update_yaxes(showgrid=False, tickfont=dict(size=11))
    hi_m, lo_m = mk['ptr_max']['metro'].split(',')[0], mk['ptr_min']['metro'].split(',')[0]
    return titled(fig, L(f"A home costs {mk['ptr_max']['price_to_rent']:.0f} years of rent in {hi_m} and {mk['ptr_min']['price_to_rent']:.0f} in {lo_m}",
                         f"ثمن المنزل يعادل إيجار {mk['ptr_max']['price_to_rent']:.0f} سنة في {hi_m} و{mk['ptr_min']['price_to_rent']:.0f} سنة في {lo_m}"),
                  L("Price-to-rent ratio: the eight highest and eight lowest of the 100 largest metros.",
                    "نسبة السعر إلى الإيجار: أعلى ثماني مناطق وأدنى ثماني بين أكبر 100 منطقة حضرية."), 470)


def metro_lines(hist: pd.DataFrame, picks: list[str]) -> go.Figure:
    fig = go.Figure()
    for i, name in enumerate(picks):
        g = hist[hist.metro == name]
        fig.add_trace(go.Scatter(x=g.date, y=g.value, mode="lines", name=name, line=dict(color=SERIES[i % 8]),
                                 hovertemplate=name.split(",")[0] + ": $%{y:,.0f}<extra></extra>"))
    fig.update_yaxes(tickprefix="$", tickformat="~s", title=L("Typical home value", "قيمة المنزل النموذجي"))
    fig.update_layout(hovermode="x unified")
    _year_axis(fig)
    return titled(fig, L("Home values in the selected metros", "قيم المنازل في المناطق المختارة"),
                  L("Zillow Home Value Index, monthly.", "مؤشر Zillow لقيم المنازل، شهريًا."), 380)


def forecast_scores(score: pd.DataFrame, fc: dict) -> go.Figure:
    s = score[score.h == 12].sort_values("mean", ascending=False)
    fig = go.Figure(go.Bar(y=[tr(v, MODEL_AR) for v in s.model], x=s["mean"], orientation="h", width=0.45,
                           marker=dict(color=[BLUE if mdl == fc["best_model"] else MUTED for mdl in s.model]),
                           text=[f"{v:.1%}" for v in s["mean"]], textposition="outside", textfont=dict(color=INK),
                           hovertemplate="%{y}: %{x:.2%} average miss<extra></extra>"))
    fig.update_xaxes(tickformat=".0%", showgrid=True, title=L("Average miss 12 months ahead (lower is better)", "متوسط الخطأ بعد 12 شهرًا (الأقل أفضل)"), range=[0, s["mean"].max() * 1.18])
    fig.update_yaxes(showgrid=False)
    _label_gap(fig)
    return titled(fig, L(f"A year ahead, the best model misses by {fc['mape_12'][fc['best_model']]:.1%} on average, against {fc['mape_12']['No change']:.1%} for assuming no change",
                         f"على مدى عام، يخطئ أفضل نموذج بمتوسط {fc['mape_12'][fc['best_model']]:.1%}، مقابل {fc['mape_12']['No change']:.1%} عند افتراض عدم التغيّر"),
                  L(f"{fc['n_forecasts']:,} forecasts: {fc['n_series']} series, {fc['n_origins']} start dates from 2011 to 2025, each using earlier data only.",
                    f"{fc['n_forecasts']:,} توقّعًا: {fc['n_series']} سلسلة و{fc['n_origins']} تاريخ بداية من 2011 إلى 2025، وكل توقّع يستخدم البيانات السابقة له فقط."), 300)


def forecast_eras(era: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for mdl, color in MODEL_COLOR.items():
        g = era[era.model == mdl].set_index("era").reindex(ERAS)
        fig.add_trace(go.Bar(x=[tr(v, ERA_AR) for v in ERAS], y=g.ape, name=tr(mdl, MODEL_AR), marker=dict(color=color), hovertemplate=mdl + ": %{y:.1%}<extra>%{x}</extra>"))
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08, legend=dict(y=-0.14, yanchor="top"))
    fig.update_yaxes(tickformat=".0%", title=L("Average miss 12 months ahead", "متوسط الخطأ بعد 12 شهرًا"))
    e = era.groupby("era").ape.min()
    return titled(fig, L(f"No model saw the 2020 to 2022 swing coming: errors tripled, to {e[ERAS[1]]:.0%} at best",
                         f"لم يتوقّع أي نموذج تقلّب 2020 إلى 2022: تضاعفت الأخطاء ثلاث مرات، إلى {e[ERAS[1]]:.0%} في أفضل الأحوال"),
                  L("The same test split by when the forecast was made. Momentum models work in steady years and fail at turning points.",
                    "الاختبار نفسه مقسّمًا حسب وقت إصدار التوقّع. نماذج الزخم تنجح في السنوات المستقرة وتفشل عند نقاط التحوّل."), 380)


def forecast_horizon(score: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for mdl, color in MODEL_COLOR.items():
        g = score[score.model == mdl].sort_values("h")
        fig.add_trace(go.Scatter(x=g.h, y=g["mean"], mode="lines+markers", name=tr(mdl, MODEL_AR), line=dict(color=color),
                                 hovertemplate=mdl + ": %{y:.1%}<extra></extra>"))
    fig.update_xaxes(tickvals=[3, 6, 12], title=L("Months ahead", "عدد الأشهر القادمة")); fig.update_yaxes(tickformat=".0%", title=L("Average miss", "متوسط الخطأ"), rangemode="tozero")
    fig.update_layout(hovermode="x unified", legend=dict(y=-0.22, yanchor="top"))
    return titled(fig, L("Error grows almost in a straight line with the horizon", "الخطأ يكبر بخط شبه مستقيم كلما بَعُد أفق التوقّع"),
                  L("Average absolute percentage error at 3, 6 and 12 months.", "متوسط الخطأ النسبي المطلق بعد 3 و6 و12 شهرًا."), 360)


def us_backtest(us: pd.DataFrame, bt: pd.DataFrame, best: str) -> go.Figure:
    b = bt[bt.model == best]
    u = us[us.date >= "2011-06-30"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=u.date, y=u.value, mode="lines", name=L("Actual", "القيمة الفعلية"), line=dict(color=INK, width=2), hovertemplate="$%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=b.target_date, y=b.forecast, mode="markers", name=L("Forecast made 12 months earlier", "توقّع صدر قبل 12 شهرًا"), marker=dict(size=9, color=BLUE),
                             customdata=b.ape, hovertemplate="forecast $%{y:,.0f}, miss %{customdata:.1%}<extra></extra>"))
    fig.update_yaxes(tickprefix="$", tickformat="~s", title=L("Typical US home value", "قيمة المنزل الأمريكي النموذجي"))
    _year_axis(fig)
    worst = b.loc[b.ape.idxmax()]
    return titled(fig, L(f"On track in steady years, {worst.ape:.0%} too low or too high around the 2021 to 2023 swing",
                         f"دقيق في السنوات المستقرة، ويخطئ بما يصل إلى {worst.ape:.0%} زيادةً أو نقصًا حول تقلّب 2021 إلى 2023"),
                  L("US index. Each dot is a forecast placed at the date it was aiming for.",
                    "المؤشر الأمريكي. كل نقطة توقّع موضوع عند التاريخ الذي كان يستهدفه."), 360)


def metro_forecast(fc_next: pd.DataFrame, m: pd.DataFrame, top: int = 25) -> go.Figure:
    f = fc_next[fc_next.region != "United States"].merge(m[["metro", "rank"]], left_on="region", right_on="metro").sort_values("rank").head(top)
    f = f.sort_values("growth")
    fig = go.Figure()
    for r in f.itertuples():
        fig.add_shape(type="line", x0=r.lo, x1=r.hi, y0=r.region, y1=r.region, line=dict(color=rgba(BLUE, 0.28), width=6))
    fig.add_trace(go.Scatter(x=f.growth, y=f.region, mode="markers", name=L("Forecast change over 12 months", "التغيّر المتوقّع خلال 12 شهرًا"), marker=dict(size=10, color=BLUE),
                             customdata=np.stack([f.lo, f.hi, f.forecast_12m], axis=1),
                             hovertemplate="%{y}: %{x:+.1%} (80% range %{customdata[0]:+.1%} to %{customdata[1]:+.1%})<br>to $%{customdata[2]:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", line=dict(color=rgba(BLUE, 0.28), width=6), name=L("80% range", "نطاق 80%")))
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    fig.update_xaxes(tickformat="+.0%", showgrid=True, title=L("Expected change in typical home value, next 12 months", "التغيّر المتوقّع في قيمة المنزل النموذجي خلال 12 شهرًا"))
    fig.update_yaxes(showgrid=False, tickfont=dict(size=11))
    both = int(((f.lo < 0) & (f.hi > 0)).sum())
    return titled(fig, L(f"For {both} of the {len(f)} largest metros the 80% range includes both a rise and a fall",
                         f"في {both} من أكبر {len(f)} منطقة حضرية يشمل نطاق 80% الصعود والهبوط معًا"),
                  L("Forecasts for the 25 largest metros. The range comes from how far past forecasts landed from the outcome.",
                    f"توقّعات أكبر {len(f)} منطقة حضرية. النطاق مأخوذ من مدى ابتعاد التوقّعات السابقة عمّا حدث فعلًا."), 600)


def yoy_fan(dist: pd.DataFrame, hist: pd.DataFrame, picks: list[str]) -> go.Figure:
    fig = go.Figure()
    band(fig, dist.date, dist.p10, dist.p90, INK, name=L("Middle 80% of the 100 largest metros", "80% الوسطى من أكبر 100 منطقة"))
    fig.add_trace(go.Scatter(x=dist.date, y=dist.p50, mode="lines", name=L("Median metro", "المنطقة الوسيطة"), line=dict(color=INK, width=1.6),
                             hovertemplate="median %{y:+.1%}<extra></extra>"))
    for i, name in enumerate(picks):
        g = hist[hist.metro == name].dropna(subset=["yoy"])
        fig.add_trace(go.Scatter(x=g.date, y=g.yoy, mode="lines", name=name, line=dict(color=[BLUE, ORANGE, AQUA][i % 3], width=1.8),
                                 hovertemplate=name.split(",")[0] + " %{y:+.1%}<extra></extra>"))
    fig.add_hline(y=0, line=dict(color=AXIS, width=1))
    fig.update_yaxes(tickformat="+.0%", title=L("Change on a year earlier", "التغيّر عن العام السابق"))
    fig.update_layout(hovermode="x unified")
    _year_axis(fig)
    return titled(fig, L("The same few metros leave the pack in every cycle, on the way up and on the way down",
                         "المناطق القليلة نفسها تبتعد عن البقية في كل دورة، صعودًا وهبوطًا"),
                  L("Year-on-year growth. The band holds the middle 80% of metros; the coloured lines are the three flagged most often.",
                    "النمو السنوي. الشريط المظلّل يضم 80% الوسطى من المناطق، والخطوط الملوّنة هي المناطق الثلاث الأكثر رصدًا."), 420)


def flags_over_time(dist: pd.DataFrame, ma: dict) -> go.Figure:
    y = dist.assign(year=dist.date.dt.year).groupby("year").n_flag.mean().reset_index()
    fig = go.Figure(go.Bar(x=y.year, y=y.n_flag, marker=dict(color=BLUE), width=0.55, hovertemplate="%{x}: %{y:.1f} metros flagged in an average month<extra></extra>"))
    fig.update_yaxes(title=L("Metros flagged in an average month", "عدد المناطق المرصودة في شهر متوسط")); fig.update_xaxes(dtick=2)
    return titled(fig, L(f"Outliers cluster in the bust and recovery years; none of the {100} metros is flagged today",
                         f"الحالات الشاذة تتركّز في سنوات الانهيار والتعافي، ولا منطقة من الـ{100} مرصودة اليوم"),
                  L(f"A metro is flagged when its growth is more than 3 robust standard deviations from the median metro that month. {ma['n_metros_ever']} metros were flagged at least once.",
                    f"تُرصد المنطقة حين يبتعد نموّها عن المنطقة الوسيطة في الشهر نفسه بأكثر من 3 انحرافات معيارية حصينة. رُصدت {ma['n_metros_ever']} منطقة مرة واحدة على الأقل."), 330)


def market_now(now: pd.DataFrame) -> go.Figure:
    n_ = now.sort_values("z")
    ends = pd.concat([n_.head(3), n_.tail(3)])
    fig = go.Figure()
    fig.add_vrect(x0=-3, x1=3, fillcolor=rgba(INK, 0.04), line_width=0)
    fig.add_trace(go.Scatter(x=n_.z, y=np.zeros(len(n_)) + RNG_JITTER[: len(n_)], mode="markers", marker=dict(size=9, color=rgba(BLUE, 0.6)),
                             customdata=np.stack([n_.metro, n_.yoy], axis=1), showlegend=False,
                             hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]:+.1%} in a year, z = %{x:.1f}<extra></extra>"))
    for k, r in enumerate(ends.itertuples()):
        fig.add_annotation(x=r.z, y=(0.85, -0.85, 0.6)[k % 3], text=f"{r.metro.split(',')[0]} {r.yoy:+.1%}", showarrow=False,
                           font=dict(size=10.5, color=INK))
    fig.update_yaxes(visible=False, range=[-1, 1])
    fig.update_xaxes(title=L("Distance from the median metro, in robust standard deviations", "البعد عن المنطقة الوسيطة، بالانحرافات المعيارية الحصينة"), showgrid=True, zeroline=True, zerolinecolor=AXIS)
    return titled(fig, L("Today every large metro sits inside the normal range", "اليوم تقع كل المناطق الحضرية الكبرى داخل النطاق الطبيعي"),
                  L("One dot per metro, placed by how far its one-year growth is from the median. The shaded zone is the unflagged range (within 3).",
                    "نقطة لكل منطقة، موضعها بحسب بُعد نموّها السنوي عن الوسيط. المساحة المظلّلة هي النطاق غير المرصود (ضمن 3)."), 250)


RNG_JITTER = np.random.default_rng(3).uniform(-0.35, 0.35, 200)


def ames_scatter(a: pd.DataFrame, sa: dict) -> go.Figure:
    fig = go.Figure()
    n_ = a[~a.flag]
    fig.add_trace(go.Scattergl(x=n_.expected, y=n_.price, mode="markers", name=L("Ordinary sale", "صفقة عادية"), marker=dict(size=4, color=rgba(INK, 0.22), line=dict(width=0)),
                               hoverinfo="skip"))
    for kind, color in (("Sold far below expected", ORANGE), ("Sold far above expected", BLUE)):
        g = a[a.flag_kind == kind]
        fig.add_trace(go.Scatter(x=g.expected, y=g.price, mode="markers", name=tr(kind, FLAG_KIND_AR), marker=dict(size=10, color=color),
                                 customdata=np.stack([g.neighborhood, g.area, g.sale_condition, g.z], axis=1),
                                 hovertemplate="Sold $%{y:,.0f}, expected $%{x:,.0f}<br>%{customdata[0]}, %{customdata[1]} sq ft<br>"
                                               "sale type: %{customdata[2]}, z = %{customdata[3]:.1f}<extra></extra>"))
    lim = [a.price.min() * 0.9, a.price.max() * 1.1]
    fig.add_trace(go.Scatter(x=lim, y=lim, mode="lines", line=dict(color=AXIS, width=1), name=L("Sold at the expected price", "بيع بالسعر المتوقع"), hoverinfo="skip"))
    fig.update_xaxes(type="log", title=L("Price expected from the house's features (log scale)", "السعر المتوقع من مواصفات المنزل (مقياس لوغاريتمي)"), tickvals=[20000, 50000, 100000, 200000, 500000], ticktext=['$20K', '$50K', '$100K', '$200K', '$500K'], showgrid=True)
    fig.update_yaxes(type="log", title=L("Actual sale price (log scale)", "سعر البيع الفعلي (مقياس لوغاريتمي)"), tickvals=[20000, 50000, 100000, 200000, 500000], ticktext=['$20K', '$50K', '$100K', '$200K', '$500K'])
    return titled(fig, L(f"{sa['n_flags']} of {sa['n']:,} sales are far from what the house's features predict; {sa['n_low']} of them sold too cheaply",
                         f"{sa['n_flags']} صفقة من {sa['n']:,} بعيدة عمّا تتنبأ به مواصفات المنزل، و{sa['n_low']} منها بيعت بأرخص من المتوقع"),
                  L(f"Each house is priced by a model that never saw it. The model explains {sa['model_r2_oof']:.0%} of price variation; a typical miss is {sa['median_abs_error']:.0%}.",
                    f"كل منزل يسعّره نموذج لم يره من قبل. يفسّر النموذج {sa['model_r2_oof']:.0%} من تفاوت الأسعار، والخطأ المعتاد {sa['median_abs_error']:.0%}."), 470)


def ames_conditions(a: pd.DataFrame, sa: dict) -> go.Figure:
    names = {c: style.rtl(v) for c, v in CONDITION_AR.items()} if is_ar() else CONDITION_EN
    g = a.groupby("sale_condition").agg(rate=("flag", "mean"), n=("flag", "size"), k=("flag", "sum")).reset_index().sort_values("rate")
    fig = go.Figure(go.Bar(y=[names[c] for c in g.sale_condition], x=g.rate, orientation="h", width=0.5,
                           marker=dict(color=[MUTED if c == "Normal" else BLUE for c in g.sale_condition]),
                           text=[L(f"{r:.1%}  ({k} of {nn})", f"{r:.1%}  ({k} من {nn})") for r, k, nn in zip(g.rate, g.k, g.n)], textposition="outside", textfont=dict(color=INK, size=11),
                           hovertemplate="%{y}: %{x:.1%} flagged<extra></extra>"))
    fig.update_xaxes(tickformat=".0%", showgrid=True, title=L("Share of sales flagged", "نسبة الصفقات المرصودة"), range=[0, g.rate.max() * 1.35])
    fig.update_yaxes(showgrid=False)
    _label_gap(fig)
    return titled(fig, L(f"The detector finds the unusual deals without being told: {sa['non_normal_among_flags']:.0%} of flags are non-standard sales, against {sa['non_normal_base']:.0%} of all sales",
                         f"الكاشف يجد الصفقات غير المعتادة دون أن يُخبَر بها: {sa['non_normal_among_flags']:.0%} من المرصود صفقات غير اعتيادية، مقابل {sa['non_normal_base']:.0%} من كل الصفقات"),
                  L("Share of sales flagged, by the sale type recorded by the assessor. Sale type was not given to the model.",
                    "نسبة الصفقات المرصودة حسب نوع البيع المسجَّل لدى جهة التقييم. نوع البيع لم يُعطَ للنموذج."), 340)


def ames_residuals(a: pd.DataFrame) -> go.Figure:
    z = a.z.clip(-10, 10)
    fig = go.Figure(go.Histogram(x=z, xbins=dict(start=-10, end=10, size=0.5), marker=dict(color=BLUE), hovertemplate="z near %{x}: %{y} sales<extra></extra>"))
    for x in (-3.5, 3.5):
        fig.add_vline(x=x, line=dict(color=INK, width=1))
    fig.add_annotation(x=-3.5, y=1, yref="paper", text=L("flag line ", "حدّ الرصد "), showarrow=False, xanchor="right", font=dict(size=11, color=INK2))
    fig.update_yaxes(type="log", title=L("Number of sales (log scale)", "عدد الصفقات (مقياس لوغاريتمي)")); fig.update_xaxes(title=L("Distance from expected price (robust z)", "البعد عن السعر المتوقع (درجة z حصينة)"))
    fig.update_layout(bargap=0.1)
    return titled(fig, L("The left tail is the long one: bargains are more common than overpayments",
                         "الطرف الأيسر هو الأطول: الصفقات الرخيصة أكثر شيوعًا من المبالغة في الدفع"),
                  L("Distribution of the gap between sale price and expected price.", "توزيع الفارق بين سعر البيع والسعر المتوقع."), 320)


def fireplace_estimates(est: pd.DataFrame, fp: dict) -> go.Figure:
    e = est.iloc[::-1]
    if is_ar():
        e = e.assign(method=[tr(v, METHOD_AR) for v in e.method])
    fig = go.Figure(go.Scatter(x=e.pct, y=e.method, mode="markers", marker=dict(size=12, color=[BLUE, BLUE, BLUE, MUTED]), showlegend=False,
                               error_x=dict(type="data", symmetric=False, array=e.hi - e.pct, arrayminus=e.pct - e.lo, color=AXIS, thickness=2, width=0),
                               text=[f"{v:+.0%}" if v > 0.2 else f"{v:+.1%}" for v in e.pct], hovertemplate="%{y}: %{x:+.1%}<extra></extra>"))
    for r in e.itertuples():
        fig.add_annotation(x=r.pct, y=r.method, text=f"{r.pct:+.0%}" if r.pct > 0.2 else f"{r.pct:+.1%}", showarrow=False, yshift=16,
                           font=dict(size=12, color=INK))
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    fig.update_xaxes(tickformat="+.0%", showgrid=True, title=L("Price difference: houses with a fireplace against houses without (95% interval)", "فرق السعر: منازل فيها مدفأة مقابل منازل بلا مدفأة (مجال 95%)"))
    fig.update_yaxes(showgrid=False)
    _label_gap(fig)
    return titled(fig, L(f"Houses with a fireplace sell for {fp['naive_pct']:.0%} more, but only about {fp['dr_pct']:.0%} of that is the fireplace",
                         f"المنازل التي فيها مدفأة تُباع بسعر أعلى {fp['naive_pct']:.0%}، لكن نصيب المدفأة نفسها نحو {fp['dr_pct']:.0%} فقط"),
                  L("The simple comparison mixes the fireplace with everything that comes with it: bigger, newer, better-built houses.",
                    "المقارنة البسيطة تخلط المدفأة بكل ما يأتي معها: منازل أكبر وأحدث وأفضل بناءً."), 330)


def fireplace_balance(bal: pd.DataFrame, fp: dict) -> go.Figure:
    b = bal.reindex(bal.before.abs().sort_values().index)
    if is_ar():
        b = b.assign(feature=[tr(v, FEATURE_AR) for v in b.feature])
    fig = go.Figure()
    for r in b.itertuples():
        fig.add_shape(type="line", x0=r.before, x1=r.after, y0=r.feature, y1=r.feature, line=dict(color=GRID, width=2))
    fig.add_trace(go.Scatter(x=b.before, y=b.feature, mode="markers", name=L("All houses", "كل المنازل"), marker=dict(size=11, color=MUTED),
                             hovertemplate="%{y} before matching: %{x:+.2f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=b.after, y=b.feature, mode="markers", name=L("Matched pairs", "الأزواج المتطابقة"), marker=dict(size=11, color=BLUE),
                             hovertemplate="%{y} after matching: %{x:+.2f}<extra></extra>"))
    fig.add_vrect(x0=-0.1, x1=0.1, fillcolor=rgba(INK, 0.05), line_width=0)
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    fig.update_xaxes(title=L("Gap between the two groups, in standard deviations", "الفجوة بين المجموعتين، بالانحرافات المعيارية"), showgrid=True); fig.update_yaxes(showgrid=False)
    _label_gap(fig)
    return titled(fig, L(f"Matching removes almost all of the built-in difference: the largest gap falls from {fp['max_smd_before']:.2f} to {fp['max_smd_after']:.2f}",
                         f"المطابقة تزيل معظم الفرق الأصلي بين المجموعتين: أكبر فجوة تنخفض من {fp['max_smd_before']:.2f} إلى {fp['max_smd_after']:.2f}"),
                  L("How different fireplace and non-fireplace houses are on each feature. The shaded zone (within 0.1) is the usual standard for a fair comparison.",
                    "مدى اختلاف المنازل التي فيها مدفأة عن التي بلا مدفأة في كل صفة. المساحة المظلّلة (ضمن 0.1) هي المعيار المعتاد للمقارنة المنصفة."), 380)


def fireplace_prices(g: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for val, name, color in ((0, L("No fireplace", "بلا مدفأة"), ORANGE), (1, L("Fireplace", "مع مدفأة"), BLUE)):
        d = g[g.has_fireplace == val]
        fig.add_trace(go.Violin(x=d.price, name=name, orientation="h", line=dict(color=color, width=1.5), fillcolor=rgba(color, 0.14),
                                box_visible=True, meanline_visible=False, points=False, spanmode="hard", showlegend=False,
                                hoverinfo="x"))
    fig.update_xaxes(tickprefix="$", tickformat="~s", title=L("Sale price", "سعر البيع"), showgrid=True, range=[0, 520000])
    fig.update_yaxes(showgrid=False)
    return titled(fig, L("The raw price gap is large and obvious, which is exactly why it misleads",
                         "فجوة السعر الخام كبيرة وواضحة، ولهذا بالذات تضلّل"),
                  L("Distribution of sale prices for normal sales, by whether the house has a fireplace.",
                    "توزيع أسعار البيع في الصفقات العادية، بحسب وجود مدفأة في المنزل."), 300)
