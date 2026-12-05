"""Build the PDF report (and the PNG figures it uses) from the processed tables.

Run:  python src/report.py              English: reports/Housing_Market_Analytics_Report.pdf, reports/figures/
      python src/report.py --lang ar    Arabic:  reports/Housing_Market_Analytics_Report_AR.pdf, reports/figures_ar/
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import style  # noqa: E402
from style import T, compact, export_figures, pct, pvalue  # noqa: E402

P = ROOT / "data" / "processed"


def main(lang: str = "en") -> None:
    style.set_lang(lang)
    import charts  # noqa: E402  (after the language is set; charts read it when they are drawn)
    from pdfkit import make_report  # noqa: E402
    ar = style.LANG == "ar"
    fig_dir = ROOT / "reports" / ("figures_ar" if ar else "figures")
    pdf = ROOT / "reports" / ("Housing_Market_Analytics_Report_AR.pdf" if ar else "Housing_Market_Analytics_Report.pdf")

    def ltr(text) -> str:
        """Signed numbers and Latin tokens keep their order inside Arabic sentences."""
        return f"<span class='ltr'>{text}</span>" if ar else str(text)

    sg = lambda v, d=1: ltr(f"{v:+.{d}%}")                      # signed percentage
    rd = lambda n: pd.read_parquet(P / f"{n}.parquet")
    R = json.loads((ROOT / "outputs" / "results.json").read_text(encoding="utf-8"))
    mk, fc, ma, sa, fp, am = (R[k] for k in ("market", "forecast", "market_anomalies", "sale_anomalies", "fireplace", "ames"))
    us, m, hist, dist, a = rd("us"), rd("metros"), rd("metro_history"), rd("yoy_distribution"), rd("ames_scored")
    best = fc["best_model"]
    top3 = [x["metro"] for x in ma["most_flagged"][:3]]
    figs = {
        "01_us_value_and_forecast": charts.us_value(us, rd("us_forecast_path"), fc),
        "02_us_growth": charts.us_yoy(us, mk),
        "03_state_map": charts.state_map(rd("states"), mk),
        "04_metro_ranking": charts.metro_ranking(m, mk),
        "05_boom_and_aftermath": charts.boom_vs_since(m, mk),
        "06_price_to_rent": charts.price_to_rent(m, mk),
        "07_forecast_scores": charts.forecast_scores(rd("forecast_scores"), fc),
        "08_forecast_by_era": charts.forecast_eras(rd("forecast_by_era")),
        "09_forecast_horizon": charts.forecast_horizon(rd("forecast_scores")),
        "10_us_backtest": charts.us_backtest(us, rd("us_backtest"), best),
        "11_metro_forecasts": charts.metro_forecast(rd("forecast_next"), m),
        "12_metros_leaving_the_pack": charts.yoy_fan(dist, hist, top3),
        "13_flags_over_time": charts.flags_over_time(dist, ma),
        "14_metros_today": charts.market_now(rd("market_now")),
        "15_sale_anomalies": charts.ames_scatter(a, sa),
        "16_flags_by_sale_type": charts.ames_conditions(a, sa),
        "17_residual_distribution": charts.ames_residuals(a),
        "18_fireplace_prices": charts.fireplace_prices(rd("fireplace_groups")),
        "19_fireplace_balance": charts.fireplace_balance(rd("fireplace_balance"), fp),
        "20_fireplace_estimates": charts.fireplace_estimates(rd("fireplace_estimates"), fp),
    }
    png = export_figures(figs, fig_dir)
    era_turn = "2020 to 2022: boom and turn"
    rent = f"${mk['us_rent']:,.0f}"

    rep = make_report(
        lang, pdf, T("Housing Market Analytics", "تحليلات سوق الإسكان"),
        T("Where US home values stand and where they are heading, which markets and sales are out of line, and what a single feature is really worth.",
          "أين تقف قيم المنازل الأمريكية وإلى أين تتجه، وأي الأسواق والصفقات خارجة عن المألوف، وما القيمة الحقيقية لميزة واحدة في المنزل."),
        [T("Abdulrahman Badawy  ·  Data analysis portfolio", "Abdulrahman Badawy  ·  معرض أعمال تحليل البيانات"),
         T(f"Data: Zillow home value and rent indices to {R['as_of']}; Ames, Iowa house sales 2006 to 2010",
           f"البيانات: مؤشرات Zillow لقيم المنازل والإيجارات حتى {ltr(R['as_of'])}، وصفقات بيع المنازل في Ames بولاية Iowa من 2006 إلى 2010"),
         T("Methods: walk-forward forecasting, robust anomaly detection, hedonic pricing, propensity-score matching",
           "الطرق: توقّع يُختبر على الماضي خطوة بخطوة، كشف حصين للحالات الشاذة، تسعير بحسب المواصفات، مطابقة المنازل المتشابهة")],
        T(f"Housing Market Analytics  ·  data as of {R['as_of']}", f"تحليلات سوق الإسكان  ·  البيانات حتى {chr(0x2066)}{R['as_of']}{chr(0x2069)}"))

    # ---- summary ----
    rep.section(T("Summary", "الخلاصة"), T("What the data says", "ماذا تقول البيانات"),
                T(f"Two public sources are used. Zillow's indices give the typical home value each month since 2000 for {R['n_metros_file']} US metro areas "
                  f"and every state, plus typical rents since 2015. The Ames file records {am['n_sales']:,} individual house sales with about 80 features each. "
                  "The first supports forecasting and market-level monitoring; the second supports sale-level checks and a like-for-like comparison.",
                  f"يعتمد التقرير على مصدرين عامّين. مؤشرات Zillow تعطي قيمة المنزل النموذجي شهريًا منذ عام 2000 في {R['n_metros_file']} منطقة حضرية أمريكية "
                  f"وفي كل ولاية، ومعها الإيجارات النموذجية منذ 2015. وملف Ames يسجّل {am['n_sales']:,} صفقة بيع منزل مع نحو 80 معلومة عن كل منزل. "
                  "المصدر الأول يخدم التوقّع ومراقبة الأسواق، والثاني يخدم فحص الصفقات المفردة والمقارنة بين منازل متشابهة."), new_page=False)
    rep.tiles([(T("Typical US home value", "قيمة المنزل الأمريكي النموذجي"), ltr(compact(mk["us_value"], "$")),
                T(f"{mk['us_yoy']:+.1%} in a year", f"{sg(mk['us_yoy'])} في عام")),
               (T("Forecast miss, 12 months ahead", "خطأ التوقّع بعد 12 شهرًا"), pct(fc["mape_12"][best]),
                T(f"{pct(fc['mape_12']['No change'])} if assuming no change", f"{pct(fc['mape_12']['No change'])} عند افتراض عدم التغيّر")),
               (T("Unusual sales flagged", "صفقات غير معتادة رُصدت"), T(f"{sa['n_flags']} of {sa['n']:,}", f"{sa['n_flags']} من {sa['n']:,}"),
                T(f"{pct(sa['non_normal_among_flags'], 0)} were non-standard deals", f"{pct(sa['non_normal_among_flags'], 0)} منها صفقات غير اعتيادية")),
               (T("What a fireplace adds", "ما تضيفه المدفأة"), T(f"about {pct(fp['dr_pct'], 0)}", f"نحو {pct(fp['dr_pct'], 0)}"),
                T(f"not the {pct(fp['naive_pct'], 0)} a simple comparison shows", f"لا {pct(fp['naive_pct'], 0)} كما تُظهر المقارنة البسيطة"))])
    rep.bullets([
        T(f"<b>Market.</b> The typical US home is worth {compact(mk['us_value'], '$')}, up {mk['us_since_2019']:.0%} since the end of 2019 and {mk['us_yoy']:+.1%} in the last year. "
          f"{mk['n_falling']} of the {mk['n_metros']} largest metros are cheaper than a year ago, and the metros that rose most in the pandemic have fallen back the most (rank correlation {mk['boom_since_corr']:.2f}).",
          f"<b>السوق.</b> المنزل الأمريكي النموذجي يساوي {ltr(compact(mk['us_value'], '$'))}، بارتفاع {mk['us_since_2019']:.0%} منذ نهاية 2019 و{sg(mk['us_yoy'])} في العام الأخير. "
          f"لكن {mk['n_falling']} من أكبر {mk['n_metros']} منطقة حضرية صارت أرخص مما كانت قبل عام، والمناطق التي ارتفعت أكثر في فترة الجائحة هي التي تراجعت أكثر بعدها "
          f"(معامل ارتباط الرتب {ltr(format(mk['boom_since_corr'], '.2f'))}، أي أن ترتيب المناطق في الصعود يكاد يكون عكس ترتيبها بعده)."),
        T(f"<b>Forecasting.</b> Over {fc['n_forecasts']:,} test forecasts a damped-trend model missed by {pct(fc['mape_12'][best])} a year ahead, {pct(fc['best_vs_nochange'], 0)} better than assuming no change. "
          f"In 2020 to 2022 every model failed: the best average miss was {pct(fc['era_best'][era_turn], 0)}. The current US forecast is {fc['us_growth']:+.1%}, with an 80% range of {fc['us_lo']:+.1%} to {fc['us_hi']:+.1%}.",
          f"<b>التوقّع.</b> في {fc['n_forecasts']:,} توقّعًا تجريبيًا على بيانات الماضي، أخطأ نموذج «التمهيد باتجاه متخامد» بمتوسط {pct(fc['mape_12'][best])} بعد عام، أي أفضل بـ{pct(fc['best_vs_nochange'], 0)} من افتراض بقاء السعر كما هو. "
          f"وفي 2020 إلى 2022 أخفقت كل النماذج: أفضل متوسط خطأ كان {pct(fc['era_best'][era_turn], 0)}. التوقّع الحالي للولايات المتحدة {sg(fc['us_growth'])}، بنطاق 80% من {sg(fc['us_lo'])} إلى {sg(fc['us_hi'])}."),
        T(f"<b>Anomalies.</b> At market level, {ma['n_metros_ever']} metros have at some point moved far from the pack; none does today. At sale level, {sa['n_flags']} sales were priced far from what their features predict, "
          f"and {pct(sa['non_normal_among_flags'], 0)} of them turned out to be foreclosures, family transfers or unfinished new homes, against {pct(sa['non_normal_base'], 0)} of all sales.",
          f"<b>الحالات الشاذة.</b> على مستوى الأسواق، ابتعدت {ma['n_metros_ever']} منطقة حضرية كثيرًا عن بقية المناطق في وقت ما، ولا منطقة تفعل ذلك اليوم. وعلى مستوى الصفقات، سُعّرت {sa['n_flags']} صفقة بعيدًا عمّا تتنبأ به مواصفات المنزل، "
          f"واتضح أن {pct(sa['non_normal_among_flags'], 0)} منها بيع بعد حجز رهن أو نقل بين أفراد الأسرة أو منازل جديدة لم تكتمل، مقابل {pct(sa['non_normal_base'], 0)} من مجموع الصفقات."),
        T(f"<b>Like-for-like test.</b> Houses with a fireplace sell for {pct(fp['naive_pct'], 0)} more. After pairing each with a similar house without one, the difference is {pct(fp['match_pct'])}; "
          f"three adjustment methods agree on roughly {pct(fp['reg_pct'], 0)} to {pct(fp['match_pct'], 0)}, or about {compact(fp['match_dollars'], '$')} on a typical house.",
          f"<b>مقارنة المثيل بالمثيل.</b> المنازل التي فيها مدفأة تُباع بسعر أعلى {pct(fp['naive_pct'], 0)}. وبعد اقتران كل منزل منها بمنزل مشابه بلا مدفأة يصير الفرق {pct(fp['match_pct'])}؛ "
          f"وثلاث طرق للتصحيح تتفق على ما بين {pct(fp['reg_pct'], 0)} و{pct(fp['match_pct'], 0)} تقريبًا، أي نحو {ltr(compact(fp['match_dollars'], '$'))} في منزل نموذجي."),
    ])
    rep.callout(T("<b>How to read this report.</b> Every number comes from the code in this project. Forecast ranges are taken from how past forecasts actually performed, and each section states its limits.",
                  "<b>كيف يُقرأ هذا التقرير.</b> كل رقم فيه ناتج من كود هذا المشروع. نطاقات التوقّع مأخوذة من أداء التوقّعات السابقة فعلًا، وكل قسم يذكر حدوده."))

    # ---- part 1 ----
    rep.section(T("Part 1", "الجزء الأول"), T("The market today", "السوق اليوم"),
                T("The Zillow Home Value Index is the typical value of homes in the middle third of the market, smoothed and seasonally adjusted.",
                  "مؤشر Zillow لقيم المنازل (ZHVI) هو القيمة النموذجية للمنازل في الثلث الأوسط من السوق، بعد تنعيم السلسلة وإزالة أثر المواسم منها."))
    rep.figure(png["01_us_value_and_forecast"], T("US typical home value since 2000, with the 12-month forecast.", "قيمة المنزل الأمريكي النموذجي منذ عام 2000 مع توقّع 12 شهرًا."))
    rep.figure(png["02_us_growth"], T("Year-on-year change in the US index.", "التغيّر السنوي في المؤشر الأمريكي."))
    rep.figure(png["03_state_map"], T("One-year change by state.", "التغيّر في عام حسب الولاية."))
    rep.figure(png["04_metro_ranking"], T("Fastest-rising and fastest-falling large metros.", "أسرع المناطق الحضرية الكبرى صعودًا وأسرعها هبوطًا."))
    rep.figure(png["05_boom_and_aftermath"], T("Pandemic-era rise against the change since mid-2022, for the 100 largest metros.",
                                               "الارتفاع في فترة الجائحة مقابل التغيّر منذ منتصف 2022، لأكبر 100 منطقة حضرية."))
    rep.figure(png["06_price_to_rent"], T("How many years of rent a typical home costs.", "كم سنة من الإيجار يعادل ثمن المنزل النموذجي."))
    rep.callout(T(f"<b>Finding.</b> The national figure hides a split market. {mk['top_yoy']['metro']} is up {mk['top_yoy']['yoy']:+.1%} in a year while {mk['bottom_yoy']['metro']} is down {abs(mk['bottom_yoy']['yoy']):.1%}; "
                  f"{mk['n_below_2022_peak']} large metros are more than 2% below their 2022 high. Typical US rent is ${mk['us_rent']:,.0f} a month, up {mk['us_rent_yoy']:.1%} in a year.",
                  f"<b>النتيجة.</b> الرقم الوطني يخفي سوقًا منقسمة. {ltr(mk['top_yoy']['metro'])} مرتفعة {sg(mk['top_yoy']['yoy'])} في عام، بينما {ltr(mk['bottom_yoy']['metro'])} منخفضة {abs(mk['bottom_yoy']['yoy']):.1%}؛ "
                  f"و{mk['n_below_2022_peak']} منطقة حضرية كبرى أدنى من قمتها في 2022 بأكثر من 2%. الإيجار الأمريكي النموذجي {ltr(rent)} شهريًا، بارتفاع {mk['us_rent_yoy']:.1%} في عام."))

    # ---- part 2 ----
    rep.section(T("Part 2", "الجزء الثاني"), T("Forecasting home values a year ahead", "توقّع قيم المنازل لعام قادم"),
                T(f"Four simple models were tested on the US index and the {mk['n_metros']} largest metros. Twice a year from 2011 to 2025, each model was given the data up to that month "
                  "and asked for the value 3, 6 and 12 months later. That gives a fair picture of how each would have done in real use.",
                  f"اختُبرت أربعة نماذج بسيطة على المؤشر الأمريكي وعلى أكبر {mk['n_metros']} منطقة حضرية. مرتين في كل عام من 2011 إلى 2025، أُعطي كل نموذج البيانات حتى ذلك الشهر فقط "
                  "وطُلبت منه القيمة بعد 3 و6 و12 شهرًا، ثم قورن جوابه بما حدث فعلًا. هذا الاختبار المتدرّج عبر الزمن (walk-forward) يعطي صورة منصفة عمّا كان سيفعله كل نموذج لو استُخدم في وقته. "
                  "أفضل النماذج هو «التمهيد باتجاه متخامد» (ETS): يمدّ الاتجاه الأخير للأسعار إلى الأمام لكنه يُضعفه شهرًا بعد شهر بدل افتراض استمراره بالقوة نفسها."))
    rep.figure(png["07_forecast_scores"], T("Average miss 12 months ahead, by model.", "متوسط الخطأ بعد 12 شهرًا لكل نموذج."))
    rep.figure(png["08_forecast_by_era"], T("The same errors split by period.", "الأخطاء نفسها مقسّمة حسب الفترة."))
    sc = rd("forecast_scores").pivot(index="model", columns="h", values="mean").sort_values(12)
    rep.table([T("Model", "النموذج"), T("3 months", "3 أشهر"), T("6 months", "6 أشهر"), T("12 months", "12 شهرًا")],
              [[charts.MODEL_AR.get(i, i) if ar else i, pct(r[3]), pct(r[6]), pct(r[12])] for i, r in sc.iterrows()], [3, 1, 1, 1])
    rep.figure(png["09_forecast_horizon"], T("Error by horizon.", "الخطأ بحسب أفق التوقّع."))
    rep.figure(png["10_us_backtest"], T("Each past 12-month forecast for the US against what happened.", "كل توقّع سابق لـ12 شهرًا للولايات المتحدة مقابل ما حدث فعلًا."))
    rep.figure(png["11_metro_forecasts"], T("Current 12-month forecasts for the 25 largest metros.", "التوقّعات الحالية لـ12 شهرًا لأكبر 25 منطقة حضرية."))
    rep.callout(T(f"<b>Honest limits.</b> The index is smoothed, which makes short-term momentum easy to forecast and turning points invisible until they have happened. "
                  f"Zillow also revises past values, so a forecaster at the time saw slightly different numbers than this test used. The 80% range ({fc['us_lo']:+.1%} to {fc['us_hi']:+.1%} for the US) is taken from the spread of past errors.",
                  f"<b>حدود يجب ذكرها.</b> المؤشر منعَّم، وهذا يجعل الزخم القريب سهل التوقّع ويجعل نقاط التحوّل غير مرئية إلى أن تقع. "
                  f"كما أن Zillow تراجع القيم السابقة، فمن كان يتوقّع في حينه رأى أرقامًا تختلف قليلًا عمّا استخدمه هذا الاختبار. ونطاق 80% (من {sg(fc['us_lo'])} إلى {sg(fc['us_hi'])} للولايات المتحدة) مأخوذ من تشتّت الأخطاء السابقة."))

    # ---- part 3 ----
    rep.section(T("Part 3", "الجزء الثالث"), T("Anomaly detection, at two levels", "كشف الحالات الشاذة على مستويين"),
                T("A market is unusual when it moves far from the other markets in the same month. A sale is unusual when its price is far from what the house's own features predict. "
                  "Both checks use the median and the median absolute deviation, so the outliers do not distort the yardstick they are measured against.",
                  "السوق غير معتادة حين تبتعد كثيرًا عن بقية الأسواق في الشهر نفسه. والصفقة غير معتادة حين يبتعد سعرها كثيرًا عمّا تتنبأ به مواصفات المنزل نفسه. "
                  "الفحصان يقيسان البعد بـ«الدرجة المعيارية الحصينة» (robust z-score): عدد الانحرافات التي تفصل القيمة عن الوسيط، محسوبة من الوسيط ومن الانحراف المطلق عنه، "
                  "فلا تشوّه القيم المتطرفة المسطرة التي تُقاس هي بها."))
    rep.h2(T("Markets that leave the pack", "أسواق تبتعد عن البقية"))
    rep.figure(png["12_metros_leaving_the_pack"], T("Year-on-year growth: the middle 80% of large metros and the three most often flagged.",
                                                    "النمو السنوي: 80% الوسطى من المناطق الحضرية الكبرى والمناطق الثلاث الأكثر رصدًا."))
    rep.figure(png["13_flags_over_time"], T("How many metros were flagged in an average month of each year.", "عدد المناطق المرصودة في شهر متوسط من كل عام."))
    rep.figure(png["14_metros_today"], T("Where each large metro stands today.", "موقع كل منطقة حضرية كبرى اليوم."))
    rep.table([T("Metro", "المنطقة الحضرية"), T("Months flagged (of about 310)", "عدد أشهر الرصد (من نحو 310)")], [[ltr(x["metro"]), x["months"]] for x in ma["most_flagged"]], [3, 2])
    rep.h2(T("Sales priced far from expectation", "صفقات بعيدة عن السعر المتوقع"))
    rep.p(T(f"A pricing model (size, quality, condition, age, basement, garage, bathrooms, lot, neighbourhood, building type, year) was fitted on four fifths of the Ames sales and used to price the remaining fifth, "
            f"five times over, so every house is priced by a model that never saw it. The model explains {pct(sa['model_r2_oof'], 0)} of the variation in price. Sales more than 3.5 robust standard deviations from their expected price are flagged.",
            f"بُني نموذج تسعير من مواصفات المنزل (المساحة، الجودة، الحالة، العمر، القبو، المرآب، الحمّامات، الأرض، الحي، نوع المبنى، سنة البيع) على أربعة أخماس صفقات Ames واستُخدم لتسعير الخُمس الباقي، "
            f"وكُرّر ذلك خمس مرات، فكل منزل يسعّره نموذج لم يره من قبل. يفسّر النموذج {pct(sa['model_r2_oof'], 0)} من تفاوت الأسعار. وتُرصد كل صفقة يبتعد سعرها عن المتوقع بأكثر من 3.5 انحراف معياري حصين."))
    rep.figure(png["15_sale_anomalies"], T("Actual against expected price for every sale.", "السعر الفعلي مقابل السعر المتوقع لكل صفقة."))
    rep.figure(png["16_flags_by_sale_type"], T("Share of sales flagged, by recorded sale type.", "نسبة الصفقات المرصودة حسب نوع البيع المسجَّل."))
    rep.figure(png["17_residual_distribution"], T("Distribution of pricing gaps.", "توزيع الفوارق بين السعر الفعلي والمتوقع."))
    rep.table([T("Sold for", "سعر البيع"), T("Expected", "المتوقع"), T("Living area", "مساحة المعيشة"), T("Neighbourhood", "الحي"), T("Sale type", "نوع البيع"), "z"],
              [[ltr(compact(x["price"], "$")), ltr(compact(x["expected"], "$")), T(f"{x['area']:,} sq ft", f"{x['area']:,} قدم مربعة"), ltr(x["neighborhood"]),
                (charts.CONDITION_AR.get(x["sale_condition"], x["sale_condition"]) if ar else x["sale_condition"]), ltr(f"{x['z']:+.1f}")] for x in sa["top"]],
              [1, 1, 1.2, 1.4, 1.2, 0.8] if not ar else [1, 1, 1.3, 1.1, 2.2, 0.7])
    rep.callout(T(f"<b>Finding.</b> The sale type was never shown to the model, yet {pct(sa['non_normal_among_flags'], 0)} of the flagged sales carry a non-standard type, {sa['lift']:.1f} times the base rate ({pvalue(sa['fisher_p'])}). "
                  f"That is evidence the detector finds real exceptions, not noise. A general-purpose Isolation Forest given the same number of flags reached only {pct(sa['iso_non_normal'], 0)}: "
                  "a model that knows what a price should be beats one that only looks for odd rows.",
                  f"<b>النتيجة.</b> لم يُعرض نوع البيع على النموذج قط، ومع ذلك {pct(sa['non_normal_among_flags'], 0)} من الصفقات المرصودة مسجَّلة بنوع غير اعتيادي، أي {sa['lift']:.1f} أضعاف النسبة العامة ({ltr(pvalue(sa['fisher_p']))}، أي أن المصادفة مستبعدة). "
                  f"هذا دليل على أن الكاشف يجد استثناءات حقيقية لا ضجيجًا. أما Isolation Forest، وهي خوارزمية عامة تبحث عن الصفوف الغريبة دون معرفة بالسعر، فبلغت {pct(sa['iso_non_normal'], 0)} فقط بالعدد نفسه من الحالات: "
                  "النموذج الذي يعرف كم ينبغي أن يكون السعر يتفوّق على نموذج يبحث عن الغرابة فحسب."))

    # ---- part 4 ----
    rep.section(T("Part 4", "الجزء الرابع"), T("A like-for-like test: what is a fireplace worth", "مقارنة المثيل بالمثيل: كم تساوي المدفأة"),
                T("There is no experiment here: nobody assigned fireplaces at random. This is the situation most business questions are in, and the risk is the same as in a badly run A/B test: "
                  "the two groups differ in many ways besides the one being studied. The answer is to make the groups comparable first.",
                  "لا توجد هنا تجربة: لم يوزّع أحد المدافئ على المنازل عشوائيًا. وهذا حال معظم أسئلة الأعمال، والخطر فيه هو نفسه في اختبار A/B سيّئ التنفيذ: "
                  "المجموعتان تختلفان في أمور كثيرة غير الأمر المدروس. والحل أن تُجعل المجموعتان قابلتين للمقارنة أولًا. "
                  "الطريقة المستخدمة تسمّى «المطابقة بدرجة الميل» (propensity-score matching): يُحسب لكل منزل احتمال أن تكون فيه مدفأة بحسب مواصفاته، "
                  "ثم يُقرن كل منزل فيه مدفأة بمنزل بلا مدفأة له الاحتمال نفسه تقريبًا، فيبقى الفرق بينهما هو المدفأة قدر الإمكان."))
    rep.figure(png["18_fireplace_prices"], T(f"Sale prices of {fp['n']:,} normal sales, by fireplace.", f"أسعار البيع في {fp['n']:,} صفقة عادية، بحسب وجود المدفأة."))
    rep.figure(png["19_fireplace_balance"], T("Differences between the two groups before and after matching.", "الفروق بين المجموعتين قبل المطابقة وبعدها."))
    rep.figure(png["20_fireplace_estimates"], T("The fireplace premium under four methods.", "علاوة المدفأة بأربع طرق."))
    est = rd("fireplace_estimates")
    rep.table([T("Method", "الطريقة"), T("Premium", "العلاوة"), T("95% interval", "مجال 95%")],
              [[charts.METHOD_AR.get(r.method, r.method) if ar else r.method, ltr(pct(r.pct, 1, True)),
                T(f"{pct(r.lo, 1, True)} to {pct(r.hi, 1, True)}", f"من {ltr(pct(r.lo, 1, True))} إلى {ltr(pct(r.hi, 1, True))}")] for r in est.itertuples()], [3, 1, 2])
    rep.p(T(f"Matching paired {fp['n_matched']:,} of the {fp['n_with']:,} fireplace houses ({pct(fp['matched_share'], 0)}) with the most similar house without one, using a score built from size, quality, condition, age, basement, garage, bathrooms, lot and neighbourhood. "
            f"{fp['n_controls_used']} comparison houses were used, some of them several times, which makes the matched interval somewhat narrower than it should be.",
            f"قرنت المطابقة {fp['n_matched']:,} من {fp['n_with']:,} منزلًا فيه مدفأة ({pct(fp['matched_share'], 0)}) بأشبه منزل بلا مدفأة، بدرجة محسوبة من المساحة والجودة والحالة والعمر والقبو والمرآب والحمّامات والأرض والحي. "
            f"استُخدم {fp['n_controls_used']} منزلًا للمقارنة، بعضها أكثر من مرة، وهذا يجعل مجال الثقة للمطابقة أضيق قليلًا مما ينبغي."))
    rep.callout(T(f"<b>Finding.</b> About nine tenths of the raw gap is explained by the kind of house that tends to have a fireplace. What remains, roughly {pct(fp['reg_pct'], 0)} to {pct(fp['match_pct'], 0)}, "
                  "is the most that can be credited to the fireplace, and features the data does not record could shrink it further. The same method applies to any question of the form \"customers who have X spend more\".",
                  f"<b>النتيجة.</b> نحو تسعة أعشار الفجوة الخام يفسّرها نوع المنزل الذي تكون فيه مدفأة عادةً. وما يبقى، بين {pct(fp['reg_pct'], 0)} و{pct(fp['match_pct'], 0)} تقريبًا، "
                  "هو أقصى ما يمكن نسبته إلى المدفأة، وقد تُصغّره أكثر مواصفات لا تسجّلها البيانات. والطريقة نفسها تصلح لأي سؤال من نوع «العملاء الذين لديهم كذا ينفقون أكثر»."))

    # ---- appendix ----
    rep.section(T("Appendix", "ملحق"), T("Data, method and limits", "البيانات والطريقة والحدود"))
    rep.bullets([
        T(f"<b>Zillow Home Value Index (ZHVI).</b> Smoothed, seasonally adjusted, middle tier (33rd to 67th percentile), all homes, monthly from {R['start']} to {R['as_of']}. Metro and state files from zillow.com/research/data. "
          f"{pct(R['missing_share_2000'], 0)} of metros have no value in 2000; the 100 largest are complete for the period used.",
          f"<b>مؤشر Zillow لقيم المنازل (ZHVI).</b> منعَّم ومعدَّل موسميًا، الشريحة الوسطى (من المئين 33 إلى 67)، كل المنازل، شهريًا من {ltr(R['start'])} إلى {ltr(R['as_of'])}. ملفات المناطق الحضرية والولايات من zillow.com/research/data. "
          f"{pct(R['missing_share_2000'], 0)} من المناطق بلا قيمة في عام 2000، أما أكبر 100 منطقة فبياناتها كاملة في الفترة المستخدمة."),
        T("<b>Zillow Observed Rent Index (ZORI).</b> Smoothed typical asking rent, monthly from 2015. Price-to-rent is the home value divided by twelve months of rent.",
          "<b>مؤشر Zillow للإيجارات المرصودة (ZORI).</b> الإيجار المطلوب النموذجي بعد التنعيم، شهريًا منذ 2015. نسبة السعر إلى الإيجار هي قيمة المنزل مقسومة على إيجار اثني عشر شهرًا."),
        T("<b>Ames housing data.</b> De Cock, D. (2011), Journal of Statistics Education 19(3): 2,930 residential sales in Ames, Iowa, 2006 to 2010, from the city assessor. One city and one period, so price levels do not generalise.",
          "<b>بيانات Ames للإسكان.</b> <span class='ltr'>De Cock, D. (2011), Journal of Statistics Education 19(3)</span>: 2,930 صفقة بيع سكنية في Ames بولاية Iowa من 2006 إلى 2010، من سجلات جهة التقييم في المدينة. مدينة واحدة وفترة واحدة، فمستويات الأسعار لا تُعمَّم."),
        T("<b>Forecast models.</b> No change; last 12 months' growth continues; half of that growth; exponential smoothing with a damped trend on the log index, fitted on the last ten years.",
          "<b>نماذج التوقّع.</b> بلا تغيير؛ استمرار نمو آخر 12 شهرًا؛ نصف ذلك النمو؛ تمهيد أسّي باتجاه متخامد على لوغاريتم المؤشر، يُضبط على آخر عشر سنوات."),
        T("<b>Market flags.</b> Year-on-year growth compared with the median of the 100 largest metros in the same month, scaled by the median absolute deviation; threshold 3.",
          "<b>رصد الأسواق.</b> النمو السنوي مقارنًا بوسيط أكبر 100 منطقة حضرية في الشهر نفسه، مقسومًا على الانحراف المطلق عن الوسيط؛ حدّ الرصد 3."),
        T("<b>Sale flags.</b> Out-of-fold residual of a log-price regression, scaled by the median absolute deviation; threshold 3.5.",
          "<b>رصد الصفقات.</b> الفارق بين لوغاريتم السعر الفعلي وما يتنبأ به انحدار لم يرَ المنزل عند بنائه، مقسومًا على الانحراف المطلق عن الوسيط؛ حدّ الرصد 3.5."),
        T("<b>Matching.</b> Logistic propensity score, nearest neighbour with replacement, caliper 0.2 standard deviations of the logit; bootstrap interval over pairs.",
          "<b>المطابقة.</b> درجة ميل من انحدار لوجستي، أقرب جار مع جواز تكرار استخدام المنزل نفسه، بفارق أقصى 0.2 انحراف معياري في الدرجة؛ ومجال الثقة بإعادة سحب الأزواج عشوائيًا (bootstrap)."),
        T("<b>Reproduce.</b> Run src/download.py, src/analysis.py and src/report.py in that order. The dashboard (app.py) reads the same tables and draws the same figures.",
          "<b>إعادة التشغيل.</b> شغّل src/download.py ثم src/analysis.py ثم src/report.py بهذا الترتيب. لوحة المعلومات (app.py) تقرأ الجداول نفسها وترسم الأشكال نفسها."),
    ])
    print("wrote", rep.build())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build the PDF report.")
    ap.add_argument("--lang", choices=["en", "ar"], default="en")
    main(ap.parse_args().lang)
