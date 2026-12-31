"""Write docs/data.js for the TowerSight dashboard.  Run: python -m src.export_web_data"""
import json

import numpy as np
import pandas as pd

from src import config as C

T = lambda n: pd.read_csv(C.TABLES / f"{n}.csv")


def r(v, n=2):
    if isinstance(v, (float, np.floating)):
        return None if not np.isfinite(v) else round(float(v), n)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def recs(df, n=2):
    return [{k: r(v, n) for k, v in row.items()} for row in df.to_dict("records")]


def main():
    zf = T("fact_zone_month")
    months = sorted(zf.month.unique()); zones = sorted(zf.zone.unique())
    cols = [c for c in zf.columns if c not in ("zone", "month")]
    fact = {c: {z: [r(zf[(zf.zone == z) & (zf.month == m)][c].sum(), 1) for m in months] for z in zones} for c in cols}
    zc = T("fact_zone_month_cause"); causes = sorted(zc.root_cause.unique())
    cause = {k: {c: {z: [r(zc[(zc.zone == z) & (zc.month == m) & (zc.root_cause == c)][k].sum(), 1) for m in months] for z in zones} for c in causes} for k in ("incidents", "hours")}
    tzm = T("fact_tenant_zone_month"); tenants = list(C.TENANTS)
    tenant = {k: {t: {z: [r(tzm[(tzm.tenant == t) & (tzm.zone == z) & (tzm.month == m)][k].sum(), 0) for m in months] for z in zones} for t in tenants} for k in ("revenue", "penalty")}
    S = pd.read_csv(C.PROC / "sites.csv")
    ex = pd.read_csv(C.RAW / "example_site_daily.csv")
    gtm = json.loads((C.MODELS / "ground_truth_meta.json").read_text())
    exs = gtm["example_sites"]
    trace = {"theft": ex[ex.site_id == exs[0]].tail(120), "clean": ex[ex.site_id == exs[3]].tail(120)}
    sm = pd.read_csv(C.PROC / "site_month_enriched.csv.gz", usecols=["site_id", "month", "availability_pct"])
    l12 = sorted(sm.month.unique())[-12:]
    av = sm[sm.month.isin(l12)].groupby("site_id").availability_pct.mean()
    bins = [0, 98, 99, 99.5, 99.8, 99.9, 99.95, 100.0001]; lab = ["< 98%", "98-99%", "99-99.5%", "99.5-99.8%", "99.8-99.9%", "99.9-99.95%", "≥ 99.95% (meets SLA)"]
    hist = pd.cut(av, bins, labels=lab, right=False).value_counts().reindex(lab).fillna(0)
    ps = T("site_ltm_pnl")
    mb = pd.cut(ps.ebitda_margin_pct, [-1000, 0, 20, 40, 60, 80, 1000], labels=["Loss-making", "0-20%", "20-40%", "40-60%", "60-80%", "80%+"]).value_counts().reindex(["Loss-making", "0-20%", "20-40%", "40-60%", "60-80%", "80%+"])
    worst = ps.sort_values("avail").head(25)
    geo = json.loads((C.ROOT / "data" / "geo" / "nigeria_states.json").read_text())
    stt = T("by_state").merge(T("genfail_by_state")[["state", "mean_risk", "high_risk_sites"]], on="state", how="left")
    S2 = S.set_index("site_id")
    pts = []
    for q in T("fuel_site_ranking_6m").head(40).itertuples():
        pts.append(dict(site=q.site_id, lat=float(S2.lat[q.site_id]), lon=float(S2.lon[q.site_id]), kind="Fuel", v=q.value_ngn))
    for q in worst.itertuples():
        pts.append(dict(site=q.site_id, lat=float(S2.lat[q.site_id]), lon=float(S2.lon[q.site_id]), kind="SLA", v=q.avail))
    for q in T("genfail_watchlist").head(30).itertuples():
        pts.append(dict(site=q.site_id, lat=float(S2.lat[q.site_id]), lon=float(S2.lon[q.site_id]), kind="Generator", v=q.risk_next_month))
    data = dict(geo=geo, points=pts,
        months=months, zones=zones, fact=fact, causes=causes, cause=cause, tenants=tenants, tenant=tenant,
        metrics=json.loads((C.OUT / "metrics.json").read_text()), models=json.loads((C.OUT / "model_metrics.json").read_text()),
        network=recs(T("network_month")), config=recs(T("by_power_config")), state=recs(stt, 4), root=recs(T("root_causes")),
        vand_heat=recs(T("vandalism_heatmap")), vendor=recs(T("vendor_shortfill")), fuel_rank=recs(T("fuel_site_ranking_6m").head(15)),
        fuel_scatter=recs(T("fuel_scatter_sample"), 0), trace={k: recs(v, 0) for k, v in trace.items()}, theft_cmp=recs(T("theft_model_comparison"), 4),
        theft_watch=recs(T("theft_watchlist").head(12)), tenancy=recs(T("tenancy_ratio_month"), 3), opp=recs(T("colocation_opportunities").head(12)), vacant=recs(T("vacant_towers").head(10)),
        margin_bins=[dict(k=k, v=int(v)) for k, v in mb.items()], avail_hist=[dict(k=k, v=int(v)) for k, v in hist.items()], worst=recs(worst),
        event=recs(T("hybrid_event_study"), 1), cand=recs(T("hybrid_candidates")[["site_id", "state", "config", "litres_saved_yr", "capex_ngn", "saving_ngn_yr", "payback_yrs", "npv_ngn_8y", "rank"]].head(15)),
        cand_scatter=recs(T("hybrid_candidates")[["payback_yrs", "saving_ngn_yr", "capex_ngn", "rank"]].iloc[::3], 2),
        cand_curve=recs(T("hybrid_candidates")[["rank", "cum_npv", "cum_capex"]].iloc[::25], 0), sens=recs(T("diesel_sensitivity"), 0),
        gf_cmp=recs(T("genfail_model_comparison"), 4), gf_band=recs(T("genfail_by_pm_band"), 4), gf_cal=recs(T("genfail_calibration"), 4), gf_watch=recs(T("genfail_watchlist").head(12)),
        fc=recs(T("forecast_network"), 0), fc_met=recs(T("forecast_metrics"), 2), dq=recs(T("dq_detection_recall")), dq_log=recs(T("dq_log")),
        integrity=recs(T("sql_integrity_checks")), xcheck=recs(T("sql_vs_pandas_crosscheck")), theft_pk=recs(T("theft_precision_at_k"), 4),
        b_top=recs(T("board_top_sites")), b_bot=recs(T("board_bottom_sites")), b_par=recs(T("board_pareto"), 2), b_q=recs(T("board_quartiles")),
        b_ten=recs(T("board_tenancy_economics")), b_sc=recs(T("board_site_scatter"), 0), b_state=recs(T("board_state_league")),
        b_unit=recs(T("board_unit_economics"), 0), b_col=recs(T("board_collections"), 0), b_age=recs(T("board_ageing"), 0),
        author=C.AUTHOR, org=C.ORG, disclaimer=C.DISCLAIMER, repo=C.REPO_URL, sla=C.SLA_TARGET,
    )
    js = "window.D=" + json.dumps(data, separators=(",", ":")) + ";"
    (C.WEB / "data.js").write_text(js)
    print("data.js", round(len(js) / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
