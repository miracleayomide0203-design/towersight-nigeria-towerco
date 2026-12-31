"""Tests: data integrity, KPI consistency, SLA and fee logic, model honesty, maps and dashboard rules."""
import json
import re

import pandas as pd

from src import config as C

P = lambda n, **k: pd.read_csv(C.PROC / (f"{n}.csv.gz" if (C.PROC / f"{n}.csv.gz").exists() else f"{n}.csv"), **k)
T = lambda n: pd.read_csv(C.TABLES / f"{n}.csv")
M = json.loads((C.OUT / "metrics.json").read_text())
MM = json.loads((C.OUT / "model_metrics.json").read_text())
SM = P("site_month_enriched")


def test_scale_and_window():
    s = P("sites")
    assert len(s) == 5000 and s.site_id.is_unique
    assert s.state.nunique() == 37
    assert SM.month.min() == "2024-01" and SM.month.max() == "2026-12" and len(SM) == 5000 * 36


def test_foreign_keys():
    s = set(P("sites").site_id)
    assert set(SM.site_id) <= s and set(P("tenancies").site_id) <= s and set(P("incidents").site_id) <= s


def test_dq_recall_and_integrity():
    r = T("dq_detection_recall")
    assert (r.detected <= r.injected).all() and r.recall_pct.min() >= 95
    assert T("sql_integrity_checks").violations.sum() == 0
    x = T("sql_vs_pandas_crosscheck"); assert x["match"].all()


def test_kpis_recompute():
    l = SM[SM.month >= "2026-01"]
    assert abs(l.revenue.sum() - M["ltm"]["revenue"]) / M["ltm"]["revenue"] < 1e-6
    assert abs(100 * l.ebitda.sum() / l.revenue.sum() - M["ltm"]["ebitda_margin_pct"]) < 0.01
    av = 100 * (1 - l.down_h_chargeable.sum() / l.hours_in_month.sum())
    assert abs(av - M["ltm"]["availability_pct"]) < 0.001


def test_sla_bands():
    t = P("tenancy_month")
    band = lambda a: 0 if a >= 99.95 else .05 if a >= 99.5 else .10 if a >= 99 else .20 if a >= 98 else .30
    smp = t.sample(5000, random_state=1)
    assert (smp.availability_pct.map(band) - smp.sla_credit_share).abs().max() < 1e-9
    assert (t.sla_penalty <= t.revenue * .3 + 1e-6).all()


def test_fee_components_add_up():
    assert ((SM.rev_usd_component + SM.rev_ngn_component + SM.rev_diesel_component) - SM.revenue).abs().max() < 1


def test_diesel_prices_and_sources():
    nw = T("network_month").set_index("month")
    assert nw.loc["2026-05", "diesel_ngn_per_litre"] == 3277 and nw.loc["2026-05", "diesel_source"] == "NBS published"
    assert nw.loc["2026-01", "diesel_ngn_per_litre"] == 1362
    assert set(nw.diesel_source) <= {"NBS published", "interpolated", "market tracker"}
    assert (nw.loc["2026-06":, "diesel_source"] != "NBS published").all()


def test_models_tested_out_of_time_and_honest():
    g = MM["gen_failure"]["results"]["Gradient boosting"]
    assert g["roc_auc"] > 0.7 and g["lift_top10"] > 3
    th = MM["theft"]["results"]; rule = [v for k, v in th.items() if k.startswith("Engineering rule")][0]
    assert all(rule["litres_caught_share"] >= v["litres_caught_share"] for v in th.values())
    f = T("forecast_metrics").set_index("method")
    assert f.MAPE.iloc[0] < f.loc["Same month last year"].MAPE and f.MAPE.iloc[0] < f.loc["Last month (naive)"].MAPE


def test_solar_npv_curve():
    c = T("hybrid_candidates")
    assert c.npv_ngn_8y.is_monotonic_decreasing and int((c.npv_ngn_8y > 0).sum()) == M["hybrid"]["positive_npv"]


def test_geo_complete():
    g = json.loads((C.ROOT / "data/geo/nigeria_states.json").read_text())
    assert len(g) == 37 and set(g) == set(P("states").state)
    for rings in g.values():
        for r in rings: assert r[0] == r[-1]


def test_dashboard_rules():
    h = (C.WEB / "index.html").read_text()
    assert "claude.ai" not in h and "Copy page data" not in h
    assert C.AUTHOR in h and "synthetic" in h.lower() and "geoBoundaries" in h
    assert re.search(r"@media\(max-width:900px\)\{\.app\{--sw:0px\}\.side", h), "mobile rule must sit in the sidebar style block"
    assert h.count("nmap($(") == 2, "maps only where geography drives the decision"


def test_board_league_and_cash():
    top, bot = T("board_top_sites"), T("board_bottom_sites")
    assert len(top) == 15 and len(bot) == 15 and top.ebitda.min() > bot.ebitda.max()
    assert (bot.revenue > 0).all() and top.why.notna().all() and bot.why.notna().all()
    q = T("board_quartiles"); assert abs(q.ebitda_share.sum() - 100) < 0.01
    c = T("board_collections"); assert (c.receivable >= -1).all()
    b = M["board"]; assert 0 < b["cash_conversion_pct"] <= 101 and b["dso_by_tenant"]["T2"] > b["dso_by_tenant"]["MTN"]


def test_charts_carry_data_labels():
    h = (C.WEB / "index.html").read_text()
    assert "plab&&!stack" in h and "labels&&stack" in h
