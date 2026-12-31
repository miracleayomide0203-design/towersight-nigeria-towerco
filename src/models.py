"""Predictive layer.

1. Fuel-theft detection (unsupervised): rules vs Isolation Forest vs combined score, scored against the hidden ground truth.
2. Generator-failure risk next month: logistic regression vs gradient boosting, chronological split.
3. Diesel demand forecast by zone-month: gradient boosting with lags vs seasonal-naive and last-month naive.
Run:  python -m src.models
"""
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor, IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src import config as C

W = lambda df, n: df.to_csv(C.TABLES / f"{n}.csv", index=False)


def theft(sm, out):
    gt = pd.read_csv(C.MODELS / "ground_truth_fuel.csv.gz")
    x = sm[sm.sensor_online & (sm.litres_expected > 50)].merge(gt, on=["site_id", "month"])
    x["truth_theft"] = (x.litres_stolen_true > 0.08 * x.litres_burned_true) | (x.litres_invoiced - x.litres_delivered_true > 0.04 * x.litres_invoiced)
    x = x.sort_values(["site_id", "month"])
    x["unexpl_pct_3m"] = x.groupby("site_id").unexplained_pct.transform(lambda s: s.rolling(3, min_periods=1).mean())
    x["inv_gap_pct"] = 100 * x.invoice_gap_l / x.litres_invoiced.replace(0, np.nan)
    x["inv_gap_pct"] = x.inv_gap_pct.fillna(0)
    feats = ["unexplained_pct", "unexpl_pct_3m", "inv_gap_pct", "dg_run_hours", "avg_load_kw"]
    test = x[x.month >= "2026-01"].copy()
    iso = IsolationForest(n_estimators=300, contamination="auto", random_state=C.SEED).fit(x[x.month < "2026-01"][feats].fillna(0))
    test["iso_score"] = -iso.score_samples(test[feats].fillna(0))
    def z(s):
        s = s.fillna(s.median()); mad = 1.4826 * (s - s.median()).abs().median()
        return (s - s.median()) / (mad if mad > 0 else s.std())
    test["rule_score"] = test.unexplained_pct
    test["unexpl_l_3m"] = test.groupby("site_id").litres_unexplained.transform(lambda s: s.rolling(3, min_periods=1).mean())
    test["combined_score"] = (test.unexpl_l_3m.clip(lower=0) + test.litres_unexplained.clip(lower=0) + test.invoice_gap_l.clip(lower=0)) * (1 + (test.unexplained_pct > 8))
    k = int(0.05 * len(test))
    res = {}
    for name, col in [("Engineering rule: >12% and >80 L unexplained (recommended)", None), ("Isolation Forest, top 5% of site-months", "iso_score"), ("Litres-ranked score, top 5% of site-months", "combined_score")]:
        if col is None:
            flag = (test.unexplained_pct > 12) & (test.litres_unexplained > 80)
        else:
            flag = test[col].rank(ascending=False, method="first") <= k
        y = test.truth_theft
        stolen = test.litres_stolen_true + (test.litres_invoiced - test.litres_delivered_true).clip(lower=0)
        res[name] = dict(flagged=int(flag.sum()), precision=float(precision_score(y, flag)), recall=float(recall_score(y, flag)),
                         litres_caught_share=float(stolen[flag].sum() / stolen.sum()), roc_auc=None if col is None else float(roc_auc_score(y, test[col])),
                         pr_auc=None if col is None else float(average_precision_score(y, test[col])))
    W(pd.DataFrame(res).T.reset_index().rename(columns={"index": "method"}), "theft_model_comparison")
    # precision-at-k curve for the combined score
    t2 = test.sort_values("combined_score", ascending=False).reset_index(drop=True)
    t2["cum_tp"] = t2.truth_theft.cumsum(); t2["k"] = np.arange(1, len(t2) + 1)
    pk = t2.iloc[[int(len(t2) * f) - 1 for f in np.linspace(0.005, 0.2, 40)]][["k", "cum_tp"]]
    pk["precision"] = pk.cum_tp / pk.k; pk["share_reviewed_pct"] = 100 * pk.k / len(t2)
    W(pk, "theft_precision_at_k")
    # site watch-list: latest month combined score per site (no ground truth used)
    last = test[test.month == test.month.max()].sort_values("combined_score", ascending=False)
    W(last[["site_id", "state", "zone", "config_now", "diesel_vendor", "litres_expected", "sensor_consumption_l", "unexplained_pct", "unexpl_pct_3m", "inv_gap_pct", "combined_score"]].head(200), "theft_watchlist")
    out["theft"] = dict(test_months=[test.month.min(), test.month.max()], test_site_months=int(len(test)), positives=int(test.truth_theft.sum()), review_share_pct=5, results=res)
    joblib.dump(iso, C.MODELS / "theft_isolation_forest.joblib")


def gen_failure(sm, out):
    x = sm.sort_values(["site_id", "month"])[["site_id", "month", "zone", "config_now", "gen_install_year", "dg_run_hours", "pm_visits", "dg_failures", "avg_load_kw"]].copy()
    g = x.groupby("site_id")
    x["dg_h_3m"] = g.dg_run_hours.transform(lambda s: s.rolling(3, min_periods=1).sum())
    x["pm_3m"] = g.pm_visits.transform(lambda s: s.rolling(3, min_periods=1).sum())
    x["pm_coverage"] = (x.pm_3m * 250 / x.dg_h_3m.replace(0, np.nan)).clip(upper=3).fillna(3)
    x["fail_6m"] = g.dg_failures.transform(lambda s: s.rolling(6, min_periods=1).sum())
    x["gen_age"] = 2024 - x.gen_install_year
    # estimated run-hours since last service at month end (from the PM log and this month's run-rate)
    pm = pd.read_csv(C.PROC / "pm_visits.csv.gz", parse_dates=["service_date"]).sort_values("service_date")
    x["month_end"] = pd.PeriodIndex(x.month, freq="M").to_timestamp(how="end").normalize()
    x = x.sort_values("month_end")
    x = pd.merge_asof(x, pm[["site_id", "service_date"]].rename(columns={"service_date": "last_pm"}), left_on="month_end", right_on="last_pm", by="site_id", direction="backward")
    x = x.sort_values(["site_id", "month"]).reset_index(drop=True)
    days_since = (x.month_end - x.last_pm).dt.days.fillna(120)
    x["est_hours_since_pm"] = (days_since * x.dg_run_hours / 30.4).clip(upper=2000)
    g = x.groupby("site_id")
    x["y"] = (g.dg_failures.shift(-1) > 0).astype(float)
    x.loc[g.month.transform("max") == x.month, "y"] = np.nan
    zones = pd.get_dummies(x.zone, prefix="z", dtype=float)
    X = pd.concat([x[["dg_run_hours", "dg_h_3m", "pm_coverage", "est_hours_since_pm", "fail_6m", "gen_age", "avg_load_kw"]], zones], axis=1)
    feats = list(X.columns)
    tr, va, te = x.month <= "2025-09", (x.month > "2025-09") & (x.month <= "2026-02"), (x.month > "2026-02") & x.y.notna()
    trva = (tr | va) & x.y.notna()
    models = {"Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
              "Gradient boosting": HistGradientBoostingClassifier(max_iter=250, learning_rate=0.06, max_leaf_nodes=15, random_state=C.SEED)}
    res, cal = {}, []
    for n, m in models.items():
        m.fit(X[trva], x.y[trva])
        p = m.predict_proba(X[te])[:, 1]; y = x.y[te]
        top = pd.Series(p).rank(ascending=False, method="first").values <= int(0.10 * len(p))
        res[n] = dict(roc_auc=float(roc_auc_score(y, p)), pr_auc=float(average_precision_score(y, p)), base_rate=float(y.mean()),
                      precision_top10=float(y[top].mean()), recall_top10=float(y[top].sum() / y.sum()), lift_top10=float(y[top].mean() / y.mean()))
        fo, mp = calibration_curve(y, p, n_bins=10, strategy="quantile")
        cal += [dict(model=n, mean_predicted=a, observed=b) for a, b in zip(mp, fo)]
        if n == "Gradient boosting":
            best = m
    W(pd.DataFrame(res).T.reset_index().rename(columns={"index": "model"}), "genfail_model_comparison"); W(pd.DataFrame(cal), "genfail_calibration")
    # drivers: average predicted risk by PM coverage band (simple, explainable)
    xt = x[te].copy(); xt["p"] = best.predict_proba(X[te])[:, 1]
    xt["pm_band"] = pd.cut(xt.pm_coverage, [-0.01, 0.5, 0.8, 1.0, 3.01], labels=["< 50% of due services", "50-80%", "80-100%", "100%+ (on schedule)"])
    W(xt.groupby("pm_band", observed=True).agg(site_months=("y", "size"), failure_rate=("y", "mean"), predicted=("p", "mean")).reset_index(), "genfail_by_pm_band")
    lastm = x.month.max(); lx = x.month == lastm
    risk = x[lx][["site_id", "zone", "config_now", "gen_age", "dg_run_hours", "pm_coverage", "est_hours_since_pm", "fail_6m"]].copy(); risk["risk_next_month"] = best.predict_proba(X[lx])[:, 1]
    W(risk.sort_values("risk_next_month", ascending=False).head(200), "genfail_watchlist")
    st = pd.read_csv(C.PROC / "sites.csv")[["site_id", "state"]]
    rs = risk.merge(st, on="site_id").groupby("state").agg(sites=("site_id", "size"), mean_risk=("risk_next_month", "mean"), high_risk_sites=("risk_next_month", lambda s: (s > 0.15).sum())).reset_index()
    W(rs, "genfail_by_state")
    out["gen_failure"] = dict(train="Jan 2024 - Sep 2025 (+ validation Oct 2025 - Feb 2026)", test="Mar - Nov 2026", results=res, features=feats)
    joblib.dump(best, C.MODELS / "genfail_gbm.joblib")


def forecast(sm, out):
    z = sm.groupby(["zone", "month"]).agg(litres=("litres_invoiced", "sum"), sites=("site_id", "nunique"), dg_h=("dg_run_hours", "sum")).reset_index()
    z = z.sort_values(["zone", "month"])
    z["lag1"] = z.groupby("zone").litres.shift(1); z["lag12"] = z.groupby("zone").litres.shift(12); z["lag2"] = z.groupby("zone").litres.shift(2)
    z["m"] = pd.PeriodIndex(z.month, freq="M").month; z["t"] = z.groupby("zone").cumcount()
    Z = pd.get_dummies(z.zone, prefix="z", dtype=float)
    X = pd.concat([z[["lag1", "lag2", "lag12", "m", "t"]], Z], axis=1)
    ok = z.lag12.notna()
    te = ok & (z.month >= "2026-07"); tr = ok & (z.month < "2026-07")
    mdl = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, random_state=C.SEED).fit(X[tr], z.litres[tr])
    z.loc[te, "model"] = mdl.predict(X[te])
    def mets(y, f):
        e = f - y
        return dict(MAE=float(np.mean(np.abs(e))), MAPE=float(100 * np.mean(np.abs(e) / y)), bias_pct=float(100 * e.sum() / y.sum()))
    res = {"Gradient boosting (lags + month)": mets(z.litres[te], z.model[te]), "Last month (naive)": mets(z.litres[te], z.lag1[te]), "Same month last year": mets(z.litres[te], z.lag12[te])}
    W(pd.DataFrame(res).T.reset_index().rename(columns={"index": "method"}), "forecast_metrics")
    net = z.groupby("month")[["litres", "model", "lag1", "lag12"]].sum(min_count=1).reset_index()
    W(net, "forecast_network")
    out["forecast"] = dict(test="Jul - Dec 2026 (6 months x 6 zones)", results=res)


def main():
    sm = pd.read_csv(C.PROC / "site_month_enriched.csv.gz")
    out = {}
    theft(sm, out); gen_failure(sm, out); forecast(sm, out)
    (C.OUT / "model_metrics.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1)[:4000])


if __name__ == "__main__":
    main()
