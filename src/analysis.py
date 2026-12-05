"""Housing market analysis: market overview, 12-month forecasts, anomaly detection and a matched comparison.

Data (see README): Zillow Home Value Index and Observed Rent Index by metro and state,
and the Ames, Iowa house sales file (De Cock, 2011).

Run:  python src/analysis.py
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import KFold
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.holtwinters import ExponentialSmoothing

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
RAW, OUT, RES = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "outputs"
RNG = np.random.default_rng(5)
N_METROS = 100          # largest metros used for forecasting and ranking
H = 12                  # forecast horizon in months

STATE_CODE = {"Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO", "Connecticut": "CT",
              "Delaware": "DE", "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL",
              "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD",
              "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT",
              "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
              "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA",
              "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT",
              "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY"}


def wide(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Zillow files are one row per region and one column per month. Return (info, months x regions)."""
    df = pd.read_csv(path)
    info = df[["RegionID", "SizeRank", "RegionName", "RegionType", "StateName"]].set_index("RegionName")
    vals = df.set_index("RegionName").iloc[:, 4:].T
    vals.index = pd.to_datetime(vals.index)
    return info, vals


# ----------------------------------------------------------------- forecasting
def forecast_models(y: pd.Series) -> dict[str, np.ndarray]:
    """12 monthly forecasts from the last point of y (levels). y holds only data known at the origin."""
    last = y.iloc[-1]
    g12 = y.iloc[-1] / y.iloc[-13] - 1
    steps = np.arange(1, H + 1)
    out = {"No change": np.full(H, last),
           "Last year's growth continues": last * (1 + g12) ** (steps / 12),
           "Half of last year's growth": last * (1 + g12 / 2) ** (steps / 12)}
    try:
        m = ExponentialSmoothing(np.log(y.iloc[-120:].values), trend="add", damped_trend=True).fit()
        out["Damped-trend smoothing (ETS)"] = np.exp(m.forecast(H))
    except Exception:
        out["Damped-trend smoothing (ETS)"] = out["Half of last year's growth"]
    return out


def walk_forward(z: pd.DataFrame, metros: list[str]) -> pd.DataFrame:
    origins = [d for d in z.index if d.month in (6, 12) and d >= pd.Timestamp("2011-12-31") and d <= z.index[-1 - H]]
    rows = []
    for name in metros:
        s = z[name].dropna()
        for o in origins:
            y = s[:o]
            if len(y) < 60:
                continue
            actual = s[o:].iloc[1:H + 1].values
            for model, f in forecast_models(y).items():
                for h in (3, 6, 12):
                    rows.append((name, o, model, h, f[h - 1], actual[h - 1]))
    bt = pd.DataFrame(rows, columns=["region", "origin", "model", "h", "forecast", "actual"])
    bt["ape"] = (bt.forecast - bt.actual).abs() / bt.actual
    bt["log_err"] = np.log(bt.actual / bt.forecast)
    bt["era"] = np.select([bt.origin < "2019-12-31", bt.origin < "2022-12-31"], ["2012 to 2019: steady years", "2020 to 2022: boom and turn"],
                          default="2023 onward")
    return bt


# -------------------------------------------------------------------- Ames sales
AMES_COLS = {"SalePrice": "price", "Gr Liv Area": "area", "Overall Qual": "quality", "Overall Cond": "condition", "Year Built": "year_built",
             "Total Bsmt SF": "basement", "Garage Cars": "garage_cars", "Full Bath": "baths", "Lot Area": "lot", "Neighborhood": "neighborhood",
             "Bldg Type": "bldg", "Central Air": "central_air", "Kitchen Qual": "kitchen", "Yr Sold": "year_sold", "Mo Sold": "month_sold",
             "Fireplaces": "fireplaces", "Sale Condition": "sale_condition", "PID": "pid", "Year Remod/Add": "year_remod"}
HEDONIC = ("np.log(price) ~ np.log(area) + quality + condition + age + np.log1p(basement) + garage_cars + baths + np.log(lot) "
           "+ C(neighborhood) + C(bldg) + C(central_air) + kitchen + C(year_sold)")


def load_ames() -> pd.DataFrame:
    a = pd.read_csv(RAW / "AmesHousing.txt", sep="\t")[list(AMES_COLS)].rename(columns=AMES_COLS)
    a["basement"] = a.basement.fillna(0); a["garage_cars"] = a.garage_cars.fillna(0)
    a["age"] = a.year_sold - a.year_built
    a["kitchen"] = a.kitchen.map({"Po": 1, "Fa": 2, "TA": 3, "Gd": 4, "Ex": 5})      # ordered grade, so a rare level never breaks a fold
    a["has_fireplace"] = (a.fireplaces > 0).astype(int)
    a["ppsf"] = a.price / a.area
    small = a.neighborhood.map(a.neighborhood.value_counts()) < 15       # tiny neighbourhoods cannot be estimated out of fold
    a.loc[small, "neighborhood"] = "Other"
    return a


def ames_anomalies(a: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Price each house with a model that never saw it (5-fold), then flag sales far from their predicted price."""
    pred = pd.Series(np.nan, index=a.index)
    for tr, te in KFold(5, shuffle=True, random_state=5).split(a):
        fit = smf.ols(HEDONIC, data=a.iloc[tr]).fit()
        pred.iloc[te] = fit.predict(a.iloc[te])
    a = a.copy()
    a["expected"] = np.exp(pred)
    a["resid"] = np.log(a.price) - pred
    scale = stats.median_abs_deviation(a.resid) * 1.4826
    a["z"] = (a.resid - a.resid.median()) / scale
    a["flag"] = a.z.abs() > 3.5
    a["flag_kind"] = np.select([a.z < -3.5, a.z > 3.5], ["Sold far below expected", "Sold far above expected"], default="")
    X = StandardScaler().fit_transform(np.column_stack([np.log(a.price), np.log(a.area), a.quality, a.age, np.log(a.lot)]))
    a["iso_flag"] = IsolationForest(n_estimators=300, contamination=float(a.flag.mean()), random_state=5).fit_predict(X) == -1
    unusual = a.sale_condition != "Normal"
    base, among = float(unusual.mean()), float(unusual[a.flag].mean())
    low = a[a.z < -3.5]
    info = {"n": int(len(a)), "n_flags": int(a.flag.sum()), "n_low": int((a.z < -3.5).sum()), "n_high": int((a.z > 3.5).sum()),
            "model_r2_oof": float(1 - ((a.resid) ** 2).sum() / ((np.log(a.price) - np.log(a.price).mean()) ** 2).sum()),
            "median_abs_error": float(np.median(np.abs(np.exp(a.resid) - 1))), "robust_sd": float(scale),
            "non_normal_base": base, "non_normal_among_flags": among, "lift": among / base,
            "low_abnormal_share": float((low.sale_condition.isin(["Abnorml", "Family"])).mean()),
            "abnormal_base": float(a.sale_condition.isin(["Abnorml", "Family"]).mean()),
            "iso_overlap": float((a.flag & a.iso_flag).sum() / a.flag.sum()),
            "iso_non_normal": float(unusual[a.iso_flag].mean()),
            "fisher_p": float(stats.fisher_exact(pd.crosstab(a.flag, unusual))[1]),
            "top": [{"pid": int(r.pid), "price": float(r.price), "expected": float(r.expected), "z": float(r.z), "area": int(r.area),
                     "neighborhood": r.neighborhood, "sale_condition": r.sale_condition}
                    for r in a.reindex(a.z.abs().sort_values(ascending=False).index).head(10).itertuples()]}
    return a, info


def fireplace_study(a: pd.DataFrame) -> tuple[dict, dict]:
    """Does a fireplace add value? Observational data, so compare like with like three ways."""
    d = a[a.sale_condition == "Normal"].copy()
    t, c = d[d.has_fireplace == 1], d[d.has_fireplace == 0]
    naive = float(t.price.mean() - c.price.mean())
    res = {"n": int(len(d)), "n_with": int(len(t)), "n_without": int(len(c)), "mean_with": float(t.price.mean()),
           "mean_without": float(c.price.mean()), "naive_diff": naive, "naive_pct": float(t.price.mean() / c.price.mean() - 1),
           "naive_p": float(stats.ttest_ind(t.price, c.price, equal_var=False).pvalue)}
    # 1. regression adjustment
    fit = smf.ols(HEDONIC.replace("~", "~ has_fireplace +"), data=d).fit(cov_type="HC3")
    b, (lo, hi) = fit.params["has_fireplace"], fit.conf_int().loc["has_fireplace"]
    res["reg_pct"], res["reg_lo"], res["reg_hi"], res["reg_p"] = float(np.exp(b) - 1), float(np.exp(lo) - 1), float(np.exp(hi) - 1), float(fit.pvalues["has_fireplace"])
    # 2. propensity-score matching: pair each fireplace house with the most similar house without one
    covs = ["log_area", "quality", "condition", "age", "log_basement", "garage_cars", "baths", "log_lot"]
    d["log_area"], d["log_basement"], d["log_lot"] = np.log(d.area), np.log1p(d.basement), np.log(d.lot)
    X = pd.concat([d[covs], pd.get_dummies(d.neighborhood, prefix="n", drop_first=True, dtype=float)], axis=1)
    Xs = StandardScaler().fit_transform(X)
    ps = LogisticRegression(C=1.0, max_iter=2000).fit(Xs, d.has_fireplace).predict_proba(Xs)[:, 1]
    d["logit"] = np.log(ps / (1 - ps))
    caliper = 0.2 * d.logit.std()
    tr, co = d[d.has_fireplace == 1], d[d.has_fireplace == 0]
    co_logit = co.logit.values
    pairs = []
    for i, v in zip(tr.index, tr.logit.values):                 # nearest neighbour, with replacement, inside the caliper
        j = np.abs(co_logit - v).argmin()
        if abs(co_logit[j] - v) <= caliper:
            pairs.append((i, co.index[j]))
    mt, mc = d.loc[[p[0] for p in pairs]], d.loc[[p[1] for p in pairs]]
    diffs = np.log(mt.price.values) - np.log(mc.price.values)
    boot = [np.mean(RNG.choice(diffs, len(diffs))) for _ in range(5000)]
    res.update({"n_matched": int(len(pairs)), "matched_share": float(len(pairs) / len(tr)), "n_controls_used": int(mc.index.nunique()),
                "match_pct": float(np.exp(diffs.mean()) - 1), "match_lo": float(np.exp(np.percentile(boot, 2.5)) - 1),
                "match_hi": float(np.exp(np.percentile(boot, 97.5)) - 1),
                "match_dollars": float(np.exp(diffs.mean()) * mc.price.mean() - mc.price.mean())})
    # 3. matched pairs plus regression on what imbalance is left
    m = pd.concat([mt.assign(w=1.0), mc.assign(w=1.0)])
    f2 = smf.ols(HEDONIC.replace("~", "~ has_fireplace +"), data=m).fit(cov_type="HC3")
    b2, (lo2, hi2) = f2.params["has_fireplace"], f2.conf_int().loc["has_fireplace"]
    res["dr_pct"], res["dr_lo"], res["dr_hi"] = float(np.exp(b2) - 1), float(np.exp(lo2) - 1), float(np.exp(hi2) - 1)
    # balance before and after matching (standardised mean differences)
    labels = {"log_area": "Living area", "quality": "Overall quality", "condition": "Condition", "age": "Age at sale",
              "log_basement": "Basement area", "garage_cars": "Garage size", "baths": "Bathrooms", "log_lot": "Lot size"}
    bal = []
    for k in covs:
        sd = np.sqrt((tr[k].var() + co[k].var()) / 2)
        bal.append({"feature": labels[k], "before": float((tr[k].mean() - co[k].mean()) / sd), "after": float((mt[k].mean() - mc[k].mean()) / sd)})
    bal = pd.DataFrame(bal)
    res["max_smd_before"], res["max_smd_after"] = float(bal.before.abs().max()), float(bal.after.abs().max())
    est = pd.DataFrame([
        {"method": "Simple comparison of averages", "pct": res["naive_pct"], "lo": np.nan, "hi": np.nan},
        {"method": "Regression on house features", "pct": res["reg_pct"], "lo": res["reg_lo"], "hi": res["reg_hi"]},
        {"method": "Matched pairs of similar houses", "pct": res["match_pct"], "lo": res["match_lo"], "hi": res["match_hi"]},
        {"method": "Matched pairs plus regression", "pct": res["dr_pct"], "lo": res["dr_lo"], "hi": res["dr_hi"]}])
    # naive interval by bootstrap on the ratio of means
    bt = [RNG.choice(t.price.values, len(t)).mean() / RNG.choice(c.price.values, len(c)).mean() - 1 for _ in range(3000)]
    est.loc[0, ["lo", "hi"]] = np.percentile(bt, [2.5, 97.5])
    res["naive_lo"], res["naive_hi"] = float(est.lo[0]), float(est.hi[0])
    return res, {"fireplace_balance": bal, "fireplace_estimates": est,
                 "fireplace_groups": d[["price", "area", "quality", "has_fireplace", "logit"]]}


# ---------------------------------------------------------------------- pipeline
def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True); RES.mkdir(parents=True, exist_ok=True)
    info, z = wide(RAW / "Metro_zhvi.csv")
    _, zs = wide(RAW / "State_zhvi.csv")
    rinfo, r = wide(RAW / "Metro_zori.csv")
    last = z.index[-1]
    res: dict = {"as_of": str(last.date()), "start": str(z.index[0].date()), "n_metros_file": int((info.RegionType == "msa").sum()),
                 "n_months": int(len(z)), "missing_share_2000": float(z.iloc[0].isna().mean()), "missing_share_latest": float(z.iloc[-1].isna().mean())}
    metros = info[info.RegionType == "msa"].sort_values("SizeRank").index[:N_METROS].tolist()
    assert z[metros].iloc[-13:].notna().all().all()

    # 1. market overview ----------------------------------------------------------
    us = z["United States"]
    usdf = pd.DataFrame({"date": us.index, "value": us.values, "yoy": us.pct_change(12).values})
    usdf.to_parquet(OUT / "us.parquet", index=False)
    lvl = z[metros]
    peak22 = lvl["2022-01-01":"2022-12-31"].max()
    m = pd.DataFrame({"metro": metros, "state": info.loc[metros, "StateName"].values, "rank": info.loc[metros, "SizeRank"].values,
                      "value": lvl.iloc[-1].values, "yoy": (lvl.iloc[-1] / lvl.iloc[-13] - 1).values,
                      "boom": (lvl.loc["2022-06-30"] / lvl.loc["2019-12-31"] - 1).values,
                      "since": (lvl.iloc[-1] / lvl.loc["2022-06-30"] - 1).values,
                      "from_2022_peak": (lvl.iloc[-1] / peak22 - 1).values,
                      "since_2000": (lvl.iloc[-1] / lvl.iloc[0] - 1).values})
    rent = r.reindex(columns=metros).iloc[-1]
    m["rent"] = rent.values
    m["rent_yoy"] = (r.reindex(columns=metros).iloc[-1] / r.reindex(columns=metros).iloc[-13] - 1).values
    m["price_to_rent"] = m.value / (m.rent * 12)
    m.to_parquet(OUT / "metros.parquet", index=False)
    long = lvl.reset_index(names="date").melt("date", var_name="metro", value_name="value")
    long["yoy"] = long.groupby("metro").value.pct_change(12)
    long.to_parquet(OUT / "metro_history.parquet", index=False)
    st = pd.DataFrame({"state": zs.columns, "value": zs.iloc[-1].values, "yoy": (zs.iloc[-1] / zs.iloc[-13] - 1).values,
                       "since_2019": (zs.iloc[-1] / zs.loc["2019-12-31"] - 1).values})
    st["code"] = st.state.map(STATE_CODE)
    st.to_parquet(OUT / "states.parquet", index=False)
    c = stats.spearmanr(m.boom, m.since)
    res["market"] = {
        "us_value": float(us.iloc[-1]), "us_yoy": float(usdf.yoy.iloc[-1]), "us_since_2000": float(us.iloc[-1] / us.iloc[0] - 1),
        "us_since_2019": float(us.iloc[-1] / us["2019-12-31"] - 1), "us_peak_yoy": float(usdf.yoy.max()),
        "us_peak_yoy_date": str(usdf.loc[usdf.yoy.idxmax(), "date"].date()), "us_trough_yoy": float(usdf.yoy.min()),
        "us_trough_yoy_date": str(usdf.loc[usdf.yoy.idxmin(), "date"].date()),
        "us_gfc_fall": float(us["2012-01-01":"2012-12-31"].min() / us["2006-01-01":"2007-12-31"].max() - 1),
        "n_metros": N_METROS, "n_falling": int((m.yoy < 0).sum()), "top_yoy": m.sort_values("yoy").iloc[-1][["metro", "yoy"]].to_dict(),
        "bottom_yoy": m.sort_values("yoy").iloc[0][["metro", "yoy"]].to_dict(),
        "boom_since_corr": float(c.statistic), "boom_since_p": float(c.pvalue), "n_below_2022_peak": int((m.from_2022_peak < -0.02).sum()),
        "median_boom": float(m.boom.median()), "dearest": m.sort_values("value").iloc[-1][["metro", "value"]].to_dict(),
        "cheapest": m.sort_values("value").iloc[0][["metro", "value"]].to_dict(),
        "ptr_median": float(m.price_to_rent.median()), "ptr_max": m.sort_values("price_to_rent").iloc[-1][["metro", "price_to_rent"]].to_dict(),
        "ptr_min": m.sort_values("price_to_rent").iloc[0][["metro", "price_to_rent"]].to_dict(), "us_rent": float(r["United States"].iloc[-1]),
        "us_rent_yoy": float(r["United States"].iloc[-1] / r["United States"].iloc[-13] - 1),
        "n_states_falling": int((st.yoy < 0).sum()),
    }

    # 2. forecasting ----------------------------------------------------------------
    bt = walk_forward(z, ["United States"] + metros)
    score = bt.groupby(["model", "h"]).ape.agg(["mean", "median"]).reset_index()
    score.to_parquet(OUT / "forecast_scores.parquet", index=False)
    era = bt[bt.h == 12].groupby(["model", "era"]).ape.mean().reset_index()
    era.to_parquet(OUT / "forecast_by_era.parquet", index=False)
    s12 = score[score.h == 12].set_index("model")["mean"]
    best = s12.idxmin()
    b = bt[(bt.model == best)]
    q = b.groupby("h").log_err.quantile([0.1, 0.9]).unstack()
    usbt = bt[(bt.region == "United States") & (bt.h == 12)].copy()
    usbt["target_date"] = usbt.origin + pd.offsets.MonthEnd(12)
    usbt.to_parquet(OUT / "us_backtest.parquet", index=False)
    qs = np.interp(np.arange(1, H + 1), [3, 6, 12], q[0.1].values), np.interp(np.arange(1, H + 1), [3, 6, 12], q[0.9].values)
    rows, paths = [], []
    for name in ["United States"] + metros:
        f = forecast_models(z[name].dropna())[best]
        rows.append({"region": name, "now": float(z[name].iloc[-1]), "forecast_12m": float(f[-1]), "growth": float(f[-1] / z[name].iloc[-1] - 1),
                     "lo": float(f[-1] * np.exp(qs[0][-1]) / z[name].iloc[-1] - 1), "hi": float(f[-1] * np.exp(qs[1][-1]) / z[name].iloc[-1] - 1)})
        if name == "United States":
            dates = pd.date_range(last + pd.offsets.MonthEnd(1), periods=H, freq="ME")
            paths = pd.DataFrame({"date": dates, "forecast": f, "lo": f * np.exp(qs[0]), "hi": f * np.exp(qs[1])})
    fc = pd.DataFrame(rows)
    fc.to_parquet(OUT / "forecast_next.parquet", index=False)
    paths.to_parquet(OUT / "us_forecast_path.parquet", index=False)
    cover = ((b[b.h == 12].log_err >= q.loc[12, 0.1]) & (b[b.h == 12].log_err <= q.loc[12, 0.9])).mean()
    fm = fc[fc.region != "United States"]
    era12 = era.pivot(index="model", columns="era", values="ape")
    res["forecast"] = {
        "best_model": best, "n_series": N_METROS + 1, "n_origins": int(bt.origin.nunique()), "n_forecasts": int((bt.h == 12).sum() / bt.model.nunique()),
        "mape_12": s12.to_dict(), "mape_by_h_best": score[score.model == best].set_index("h")["mean"].to_dict(),
        "best_vs_nochange": float(1 - s12[best] / s12["No change"]), "best_vs_trend": float(1 - s12[best] / s12["Last year's growth continues"]),
        "era_best": era12.loc[best].to_dict(), "era_nochange": era12.loc["No change"].to_dict(), "era_trend": era12.loc["Last year's growth continues"].to_dict(),
        "us_now": float(us.iloc[-1]), "us_forecast": float(fc.forecast_12m[0]), "us_growth": float(fc.growth[0]), "us_lo": float(fc.lo[0]), "us_hi": float(fc.hi[0]),
        "interval_80_log": [float(q.loc[12, 0.1]), float(q.loc[12, 0.9])], "interval_in_sample_coverage": float(cover),
        "n_metros_up": int((fm.growth > 0).sum()), "n_metros_down": int((fm.growth < 0).sum()),
        "top_growth": fm.sort_values("growth").iloc[-1][["region", "growth"]].to_dict(),
        "bottom_growth": fm.sort_values("growth").iloc[0][["region", "growth"]].to_dict(),
        "worst_miss": {"origin": str(usbt.loc[usbt.ape.idxmax(), "origin"].date()), "model": usbt.loc[usbt.ape.idxmax(), "model"],
                       "ape": float(usbt.ape.max())},
    }

    # 3a. market anomalies: metros far from the pack ------------------------------------
    yoy = lvl.pct_change(12).dropna(how="all")
    med = yoy.median(axis=1)
    mad = yoy.sub(med, axis=0).abs().median(axis=1) * 1.4826
    zc = yoy.sub(med, axis=0).div(mad, axis=0)
    dist = pd.DataFrame({"date": yoy.index, "p10": yoy.quantile(0.1, axis=1).values, "p50": med.values, "p90": yoy.quantile(0.9, axis=1).values,
                         "spread": mad.values, "n_flag": (zc.abs() > 3).sum(axis=1).values})
    dist.to_parquet(OUT / "yoy_distribution.parquet", index=False)
    fl = zc.reset_index(names="date").melt("date", var_name="metro", value_name="z").dropna()
    fl["yoy"] = yoy.reset_index(names="date").melt("date", var_name="metro", value_name="yoy").dropna().yoy.values
    fl = fl[fl.z.abs() > 3]
    fl.to_parquet(OUT / "market_flags.parquet", index=False)
    now = pd.DataFrame({"metro": metros, "z": zc.iloc[-1].values, "yoy": yoy.iloc[-1].values}).sort_values("z")
    now.to_parquet(OUT / "market_now.parquet", index=False)
    months_flagged = fl.groupby("metro").size().sort_values(ascending=False)
    res["market_anomalies"] = {
        "n_metro_months": int(zc.notna().sum().sum()), "n_flags": int(len(fl)), "flag_rate": float(len(fl) / zc.notna().sum().sum()),
        "n_metros_ever": int(fl.metro.nunique()), "now_flagged": now[now.z.abs() > 3][["metro", "z", "yoy"]].to_dict("records"),
        "most_flagged": [{"metro": k, "months": int(v)} for k, v in months_flagged.head(5).items()],
        "peak_spread_date": str(dist.loc[dist.spread.idxmax(), "date"].date()), "peak_spread": float(dist.spread.max()),
        "spread_now": float(dist.spread.iloc[-1]), "median_now": float(med.iloc[-1]),
        "peak_flag_month": str(dist.loc[dist.n_flag.idxmax(), "date"].date()), "peak_flag_count": int(dist.n_flag.max()),
    }

    # 3b. sale-level anomalies and 4. matched comparison (Ames) --------------------------------
    a = load_ames()
    scored, ames_info = ames_anomalies(a)
    scored.to_parquet(OUT / "ames_scored.parquet", index=False)
    res["ames"] = {"n_sales": int(len(a)), "years": [int(a.year_sold.min()), int(a.year_sold.max())], "median_price": float(a.price.median()),
                   "median_area": float(a.area.median()), "sale_condition": a.sale_condition.value_counts().to_dict()}
    res["sale_anomalies"] = ames_info
    fp, frames = fireplace_study(a)
    for k, v in frames.items():
        v.to_parquet(OUT / f"{k}.parquet", index=False)
    res["fireplace"] = fp

    (RES / "results.json").write_text(json.dumps(res, indent=2, default=float), encoding="utf-8")
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
