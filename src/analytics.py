"""Core analytics: energy, fuel integrity, uptime & SLA, outages, tenancy & revenue, P&L, solar ROI.

Every money figure is in Nigerian naira at the month's own prices unless the column says otherwise.
Run:  python -m src.analytics
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src import config as C

P = lambda n, **k: pd.read_csv(C.PROC / (f"{n}.csv.gz" if (C.PROC / f"{n}.csv.gz").exists() else f"{n}.csv"), **k)
W = lambda df, n: df.to_csv(C.TABLES / f"{n}.csv", index=False)
BULK_DISCOUNT = 0.92          # towercos buy at depot/bulk rates below NBS retail
LITRES_PER_DG_HOUR_PRIOR = None


def load():
    d = dict(states=P("states"), sites=P("sites", parse_dates=["hybrid_conversion_date"]), ten=P("tenancies", parse_dates=["start_date", "end_date"]),
             macro=P("macro_monthly"), sm=P("site_month_energy"), dlv=P("fuel_deliveries", parse_dates=["delivery_date"]),
             inc=P("incidents", parse_dates=["start_time"]), pm=P("pm_visits", parse_dates=["service_date"]), fail=P("generator_failures", parse_dates=["failure_date"]))
    return d


def site_month(d):
    """One row per site-month with energy, fuel, downtime, availability, cost and revenue."""
    S, sm, mac = d["sites"], d["sm"].copy(), d["macro"].set_index("month")
    st = d["states"].set_index("state")
    sm = sm.merge(S[["site_id", "state", "zone", "area", "power_config", "gen_kva", "gen_install_year", "hybrid_conversion_date", "diesel_vendor", "solar_kwp", "battery_kwh"]], on="site_id")
    sm["diesel_price"] = sm.month.map(mac.diesel_ngn_per_litre) * sm.state.map(st.diesel_premium) * BULK_DISCOUNT
    sm["fx"] = sm.month.map(mac.usd_ngn)
    mstart = pd.PeriodIndex(sm.month, freq="M").to_timestamp()
    sm["config_now"] = np.where(sm.hybrid_conversion_date.notna() & (sm.hybrid_conversion_date <= mstart + pd.offsets.MonthEnd(0)), "Solar hybrid (converted)", sm.power_config)
    sm["diesel_cost"] = sm.litres_invoiced * sm.diesel_price
    sm["grid_kwh"] = sm.grid_hours * sm.avg_load_kw
    sm["grid_cost"] = sm.grid_kwh * sm.month.map(mac.grid_tariff_ngn_per_kwh)
    # downtime from incidents
    I = d["inc"].dropna(subset=["duration_h"]).copy(); I["month"] = I.start_time.dt.to_period("M").astype(str)
    pw = I[I.affects_power]
    g = lambda q: q.groupby(["site_id", "month"]).duration_h.sum()
    k = sm.set_index(["site_id", "month"]).index
    sm["down_h_chargeable"] = g(pw[pw.sla_chargeable]).reindex(k).fillna(0).values
    sm["down_h_excluded"] = g(pw[~pw.sla_chargeable]).reindex(k).fillna(0).values
    sm["hours_in_month"] = sm.days * 24
    sm["availability_pct"] = (100 * (1 - (sm.down_h_chargeable / sm.hours_in_month).clip(upper=1))).round(4)
    sm["incidents_n"] = I.groupby(["site_id", "month"]).size().reindex(k).fillna(0).values
    # maintenance & other opex (illustrative unit costs, NGN, escalated with NG CPI)
    cpi = sm.month.map(mac.ng_cpi_index) / 100
    pmn = d["pm"].assign(month=d["pm"].service_date.dt.to_period("M").astype(str)).groupby(["site_id", "month"]).size().reindex(k).fillna(0).values
    fl = d["fail"].assign(month=d["fail"].failure_date.dt.to_period("M").astype(str)).groupby(["site_id", "month"]).size().reindex(k).fillna(0).values
    vand = I[I.root_cause == "Equipment theft / vandalism"].groupby(["site_id", "month"]).size().reindex(k).fillna(0).values
    sm["pm_visits"], sm["dg_failures"] = pmn, fl
    sm["maintenance_cost"] = (pmn * 165_000 + fl * 620_000 + sm.incidents_n * 95_000 + np.where(sm.battery_kwh > 0, 55_000, 0)) * cpi
    sm["security_cost"] = 210_000 * sm.state.map(st.security_risk) * cpi
    sm["vandalism_repair_cost"] = vand * 1_850_000 * cpi
    sm["site_rent_cost"] = np.where(sm.area == "Urban", 310_000, 150_000) * cpi
    sm["levies_insurance_cost"] = (38_000 + 42_000) * cpi
    sm["opex_total"] = sm[["diesel_cost", "grid_cost", "maintenance_cost", "security_cost", "vandalism_repair_cost", "site_rent_cost", "levies_insurance_cost"]].sum(axis=1)
    return sm


def tenancy_month(d, sm):
    """Revenue and SLA credits per active tenancy-month."""
    T, mac = d["ten"], d["macro"].set_index("month")
    months = pd.period_range(C.START, C.END, freq="M")
    rows = []
    base_fx, base_diesel = 1500.0, mac.diesel_ngn_per_litre.iloc[0]
    q_diesel = mac.diesel_ngn_per_litre.rolling(3).mean().shift(1).bfill()    # quarterly-average, one-month lag
    for m in months:
        ms, me = m.to_timestamp(), m.to_timestamp(how="end")
        a = T[(T.start_date <= me) & (T.end_date.isna() | (T.end_date > ms))]
        yr_i = m.year - 2024 + (1 if m.month >= 1 else 0)
        rows.append(a.assign(month=str(m)))
    tm = pd.concat(rows, ignore_index=True)
    mm = tm.month
    us_esc = (1.025) ** (pd.PeriodIndex(mm, freq="M").year - 2023)
    ngcpi_jan = mac.ng_cpi_index.groupby(pd.PeriodIndex(mac.index, freq="M").year).first()
    ng_esc = np.minimum(pd.PeriodIndex(mm, freq="M").year.map(ngcpi_jan).values / 100, np.power(1.20, pd.PeriodIndex(mm, freq="M").year - 2023))
    sp = C.FEE_SPLIT
    cfg = tm.site_id.map(d["sites"].set_index("site_id").power_config)
    pwr_mult = np.where(cfg.str.contains("off-grid"), 1.30, 0.80)
    tm["rev_usd_component"] = tm.fee_usd_base * sp["usd"] * us_esc * mm.map(mac.usd_ngn)
    tm["rev_ngn_component"] = tm.fee_usd_base * sp["ngn"] * base_fx * ng_esc
    tm["rev_diesel_component"] = tm.fee_usd_base * sp["diesel"] * base_fx * pwr_mult * (mm.map(q_diesel) / base_diesel)
    tm["revenue"] = tm.rev_usd_component + tm.rev_ngn_component + tm.rev_diesel_component
    av = sm.set_index(["site_id", "month"]).availability_pct
    tm["availability_pct"] = av.reindex(pd.MultiIndex.from_arrays([tm.site_id, tm.month])).values
    credit = np.select([tm.availability_pct >= b for b, _ in C.SLA_BANDS], [c for _, c in C.SLA_BANDS], 0.30)
    tm["sla_credit_share"] = credit
    tm["sla_penalty"] = tm.revenue * credit
    return tm


def fuel_integrity(sm):
    """Expected litres from generator run-hours and load; compare with tank-sensor consumption and invoices."""
    from sklearn.linear_model import HuberRegressor
    x = sm[sm.sensor_online & (sm.dg_run_hours > 20)].copy()
    age = 2024 - x.gen_install_year
    X = np.c_[x.dg_run_hours, x.dg_run_hours * x.avg_load_kw, x.dg_run_hours * age]
    # robust fit: thieves are a minority, so Huber loss keeps them from bending the norm
    hub = HuberRegressor(epsilon=1.2, fit_intercept=False, max_iter=500).fit(X, x.sensor_consumption_l)
    coef = hub.coef_
    age_all = 2024 - sm.gen_install_year
    sm["litres_expected"] = (coef[0] * sm.dg_run_hours + coef[1] * sm.dg_run_hours * sm.avg_load_kw + coef[2] * sm.dg_run_hours * age_all).clip(lower=0)
    sm["litres_unexplained"] = (sm.sensor_consumption_l - sm.litres_expected)
    sm["unexplained_pct"] = np.where(sm.litres_expected > 50, 100 * sm.litres_unexplained / sm.litres_expected, np.nan)
    sm["invoice_gap_l"] = sm.litres_invoiced - (sm.sensor_tank_end_l - sm.sensor_tank_start_l + sm.sensor_consumption_l)
    return sm, coef


def main():
    d = load()
    sm = site_month(d)
    sm, coef = fuel_integrity(sm)
    tm = tenancy_month(d, sm)
    # attach revenue & penalties to site-month
    rv = tm.groupby(["site_id", "month"])[["revenue", "sla_penalty", "rev_usd_component", "rev_ngn_component", "rev_diesel_component"]].sum()
    k = pd.MultiIndex.from_arrays([sm.site_id, sm.month])
    for c in rv.columns:
        sm[c] = rv[c].reindex(k).fillna(0).values
    sm["ebitda"] = sm.revenue - sm.sla_penalty - sm.opex_total
    # deliveries short-fill
    dl = d["dlv"].dropna(subset=["sensor_received_litres"]).copy()
    dl["short_l"] = dl.invoiced_litres - dl.sensor_received_litres
    dl["short_pct"] = 100 * dl.short_l / dl.invoiced_litres
    vend = dl.groupby("vendor").agg(tickets=("ticket_id", "size"), litres_invoiced=("invoiced_litres", "sum"), litres_short=("short_l", "sum"),
                                    tickets_short_gt2pct=("short_pct", lambda s: (s > 2).sum())).reset_index()
    vend["short_pct"] = 100 * vend.litres_short / vend.litres_invoiced
    dl["month"] = dl.delivery_date.dt.to_period("M").astype(str)
    price = sm.groupby("month").diesel_price.mean()
    vend["short_value_ngn"] = dl.assign(v=dl.short_l * dl.month.map(price)).groupby("vendor").v.sum().reindex(vend.vendor).values
    W(vend.sort_values("short_pct", ascending=False), "vendor_shortfill")
    # ---------------------------------------------------------------- monthly facts by zone (dashboard)
    sm["litres_used"] = sm.sensor_consumption_l.fillna(sm.litres_expected)
    sm["breach"] = (sm.availability_pct < C.SLA_TARGET).astype(int)
    sm["flag_unexplained"] = ((sm.unexplained_pct > 12) & (sm.litres_unexplained > 80)).astype(int)
    sm["unexplained_pos_l"] = sm.litres_unexplained.clip(lower=0).where(sm.flag_unexplained == 1, 0).fillna(0)
    agg_cols = dict(sites=("site_id", "nunique"), revenue=("revenue", "sum"), penalty=("sla_penalty", "sum"), opex=("opex_total", "sum"), ebitda=("ebitda", "sum"),
                    diesel_cost=("diesel_cost", "sum"), grid_cost=("grid_cost", "sum"), maint=("maintenance_cost", "sum"), security=("security_cost", "sum"),
                    vandal=("vandalism_repair_cost", "sum"), rent=("site_rent_cost", "sum"), levies=("levies_insurance_cost", "sum"),
                    litres_inv=("litres_invoiced", "sum"), litres_used=("litres_used", "sum"), litres_exp=("litres_expected", "sum"), litres_unexpl=("unexplained_pos_l", "sum"),
                    grid_h=("grid_hours", "sum"), solar_h=("solar_hours", "sum"), batt_h=("battery_hours", "sum"), dg_h=("dg_run_hours", "sum"),
                    hours=("hours_in_month", "sum"), down_ch=("down_h_chargeable", "sum"), down_ex=("down_h_excluded", "sum"), breaches=("breach", "sum"),
                    incidents=("incidents_n", "sum"), dg_fail=("dg_failures", "sum"), rev_usd=("rev_usd_component", "sum"), rev_ngn=("rev_ngn_component", "sum"),
                    rev_dsl=("rev_diesel_component", "sum"), flagged=("flag_unexplained", "sum"))
    zf = sm.groupby(["zone", "month"]).agg(**agg_cols).reset_index()
    tz = tm.assign(zone=tm.site_id.map(d["sites"].set_index("site_id").zone)).groupby(["zone", "month"]).agg(tenancies=("tenancy_id", "size")).reset_index()
    zf = zf.merge(tz, on=["zone", "month"])
    W(zf, "fact_zone_month")
    # tenant monthly (revenue, penalties, availability experienced)
    tt = tm.groupby(["tenant", "month"]).agg(tenancies=("tenancy_id", "size"), revenue=("revenue", "sum"), penalty=("sla_penalty", "sum"),
                                              breaches=("sla_credit_share", lambda s: (s > 0).sum())).reset_index()
    W(tt, "fact_tenant_month")
    tz2 = tm.assign(zone=tm.site_id.map(d["sites"].set_index("site_id").zone)).groupby(["tenant", "zone", "month"]).agg(revenue=("revenue", "sum"), penalty=("sla_penalty", "sum"), tenancies=("tenancy_id", "size")).reset_index()
    W(tz2, "fact_tenant_zone_month")
    # ---------------------------------------------------------------- energy
    mac = d["macro"]
    nm = sm.groupby("month").agg(diesel_price=("diesel_price", "mean"), litres=("litres_invoiced", "sum"), diesel_cost=("diesel_cost", "sum"), grid_h=("grid_hours", "sum"),
                                  solar_h=("solar_hours", "sum"), batt_h=("battery_hours", "sum"), dg_h=("dg_run_hours", "sum"), revenue=("revenue", "sum"),
                                  rev_dsl=("rev_diesel_component", "sum"), opex=("opex_total", "sum"), ebitda=("ebitda", "sum"), penalty=("sla_penalty", "sum")).reset_index()
    nm = nm.merge(mac[["month", "diesel_ngn_per_litre", "diesel_source", "usd_ngn"]], on="month")
    W(nm, "network_month")
    cfgm = sm.groupby(["config_now"]).agg(site_months=("site_id", "size"), litres_per_site_month=("litres_invoiced", "mean"), dg_h=("dg_run_hours", "mean"),
                                           avail=("availability_pct", "mean"), energy_cost=("diesel_cost", "mean"), ebitda=("ebitda", "mean"), revenue=("revenue", "mean")).reset_index()
    cfgm["ebitda_margin_pct"] = 100 * cfgm.ebitda / cfgm.revenue
    W(cfgm, "by_power_config")
    stz = sm.groupby("state").agg(zone=("zone", "first"), sites=("site_id", "nunique"), litres=("litres_invoiced", "sum"), diesel_price=("diesel_price", "mean"),
                                   avail=("availability_pct", "mean"), breaches=("breach", "mean"), incidents=("incidents_n", "sum"), ebitda=("ebitda", "sum"), revenue=("revenue", "sum"),
                                   unexpl=("unexplained_pos_l", "sum")).reset_index()
    I = d["inc"].dropna(subset=["duration_h"])
    I = I.merge(d["sites"][["site_id", "state", "zone"]], on="site_id")
    stz["vandal_per100"] = stz.state.map(I[I.root_cause.isin(["Equipment theft / vandalism", "Access denial (community / landlord)"])].groupby("state").size()) / stz.sites * 100 / 3
    stz["incidents_per100_yr"] = stz.incidents / stz.sites * 100 / 3
    stz["ebitda_margin_pct"] = 100 * stz.ebitda / stz.revenue
    stz = stz.merge(d["states"][["state", "tile_col", "tile_row", "avg_grid_hours_per_day", "security_risk"]], on="state")
    W(stz, "by_state")
    # ---------------------------------------------------------------- outages
    I["month"] = I.start_time.dt.to_period("M").astype(str)
    rc = I.groupby("root_cause").agg(incidents=("incident_id", "size"), hours=("duration_h", "sum"), mttr_h=("duration_h", "median"), p90_h=("duration_h", lambda s: s.quantile(.9)),
                                     chargeable_share=("sla_chargeable", "mean"), affects_power=("affects_power", "first")).reset_index().sort_values("hours", ascending=False)
    W(rc, "root_causes")
    W(I.groupby(["zone", "month", "root_cause"]).agg(incidents=("incident_id", "size"), hours=("duration_h", "sum")).reset_index(), "fact_zone_month_cause")
    I["dow"], I["hour"] = I.start_time.dt.dayofweek, I.start_time.dt.hour
    W(I[I.root_cause.isin(["Equipment theft / vandalism"])].groupby(["dow", "hour"]).size().rename("incidents").reset_index(), "vandalism_heatmap")
    # ---------------------------------------------------------------- fuel integrity site ranking (last 6 months)
    last6 = sorted(sm.month.unique())[-6:]
    rec = sm[sm.month.isin(last6) & sm.sensor_online]
    sr = rec.groupby("site_id").agg(state=("state", "first"), zone=("zone", "first"), config=("config_now", "first"), vendor=("diesel_vendor", "first"),
                                    expected_l=("litres_expected", "sum"), sensor_l=("sensor_consumption_l", "sum"), invoiced_l=("litres_invoiced", "sum"),
                                    months_flagged=("flag_unexplained", "sum"), price=("diesel_price", "mean")).reset_index()
    sr["unexplained_l"] = sr.sensor_l - sr.expected_l
    sr["unexplained_pct"] = 100 * sr.unexplained_l / sr.expected_l.replace(0, np.nan)
    sr["value_ngn"] = sr.unexplained_l.clip(lower=0) * sr.price
    W(sr.sort_values("value_ngn", ascending=False), "fuel_site_ranking_6m")
    sc = rec.sample(min(2500, len(rec)), random_state=3)[["site_id", "month", "litres_expected", "sensor_consumption_l", "flag_unexplained", "config_now"]]
    W(sc, "fuel_scatter_sample")
    # ---------------------------------------------------------------- tenancy & revenue
    sites_m = sm.groupby("month").site_id.nunique()
    ten_m = tm.groupby("month").size()
    tr = pd.DataFrame({"month": ten_m.index, "tenancies": ten_m.values, "sites": sites_m.reindex(ten_m.index).values})
    tr["tenancy_ratio"] = tr.tenancies / tr.sites
    T = d["ten"]
    tr["new_colocations"] = [((T.start_date.dt.to_period("M").astype(str) == m) & (T.start_date >= "2024-01-01")).sum() for m in tr.month]
    tr["churned"] = [(T.end_date.dt.to_period("M").astype(str) == m).sum() for m in tr.month]
    W(tr, "tenancy_ratio_month")
    lastm = sm.month.max()
    last = sm[sm.month.isin(sorted(sm.month.unique())[-12:])]
    ps = last.groupby("site_id").agg(revenue=("revenue", "sum"), ebitda=("ebitda", "sum"), tenants=("tenants_active", "max"), config=("config_now", "last"),
                                     state=("state", "first"), zone=("zone", "first"), litres=("litres_invoiced", "sum"), avail=("availability_pct", "mean")).reset_index()
    ps["ebitda_margin_pct"] = 100 * ps.ebitda / ps.revenue
    W(ps, "site_ltm_pnl")
    S = d["sites"]
    demand_states = ["Lagos", "FCT", "Rivers", "Kano", "Oyo", "Ogun", "Kaduna", "Anambra", "Delta", "Edo"]
    opp = ps.merge(S[["site_id", "height_m", "structure", "area"]], on="site_id")
    active_now = set(tm[tm.month == lastm].site_id)
    ten_cnt = tm[tm.month == lastm].groupby("site_id").size()
    opp["tenants_now"] = opp.site_id.map(ten_cnt).fillna(0)
    full_year = opp.revenue >= 0.85 * ps[ps.site_id.isin(ten_cnt[ten_cnt == 1].index)].revenue.median()
    opp = opp[(opp.tenants_now == 1) & opp.state.isin(demand_states) & (opp.height_m >= 30) & full_year]
    W(opp.sort_values("ebitda_margin_pct"), "colocation_opportunities")
    vac = S[~S.site_id.isin(active_now)][["site_id", "state", "zone", "power_config"]].copy()
    vac["opex_ltm"] = vac.site_id.map(last.groupby("site_id").opex_total.sum())
    W(vac.sort_values("opex_ltm", ascending=False), "vacant_towers")
    # ---------------------------------------------------------------- solar hybrid: measured effect on converted sites (diff-in-diff) + ROI ranking
    conv = S[S.hybrid_conversion_date.notna()][["site_id", "hybrid_conversion_date"]]
    smx = sm[sm.hybrid_conversion_date.notna()].copy()
    mp = pd.PeriodIndex(smx.month, freq="M"); cp = smx.hybrid_conversion_date.dt.to_period("M")
    smx["rel"] = (mp.year - cp.dt.year.values) * 12 + (mp.month - cp.dt.month.values)
    pre = smx[smx.rel.between(-6, -1)].groupby("site_id").litres_invoiced.mean()
    post = smx[smx.rel.between(2, 7)].groupby("site_id").litres_invoiced.mean()
    both = pre.index.intersection(post.index)
    ctrl = sm[sm.power_config.eq("DG only (off-grid)") & sm.hybrid_conversion_date.isna()].groupby("month").litres_invoiced.mean()
    ctrl_change = []
    for s_ in both:
        cd = conv.set_index("site_id").hybrid_conversion_date[s_].to_period("M")
        pm_ = [str(cd + k) for k in range(-6, 0)]; qm = [str(cd + k) for k in range(2, 8)]
        ctrl_change.append(ctrl.reindex(qm).mean() / ctrl.reindex(pm_).mean())
    did = pd.DataFrame({"site_id": both, "pre_l": pre[both].values, "post_l": post[both].values, "control_ratio": ctrl_change})
    did["reduction_pct"] = 100 * (1 - did.post_l / (did.pre_l * did.control_ratio))
    W(did, "hybrid_did")
    event = smx[smx.rel.between(-6, 9)].groupby("rel").litres_invoiced.mean().reset_index()
    W(event, "hybrid_event_study")
    red = float(did.reduction_pct.median()) / 100
    cand = ps.merge(S[["site_id", "power_config", "hybrid_conversion_date"]], on="site_id")
    cand = cand[cand.config.isin(["DG only (off-grid)", "Grid + DG"]) & cand.hybrid_conversion_date.isna()].copy()
    loadkw = sm[sm.month == lastm].set_index("site_id").avg_load_kw
    cand["load_kw"] = cand.site_id.map(loadkw)
    cand["solar_kwp"] = np.ceil(cand.load_kw * 3.0)
    cand["battery_kwh"] = np.ceil(cand.load_kw * 7 / 4.8) * 4.8
    cand["capex_ngn"] = cand.solar_kwp * C.SOLAR_CAPEX_NGN_PER_KWP + cand.battery_kwh * C.LITHIUM_CAPEX_NGN_PER_KWH + 8_000_000
    fwd_price = float(sm[sm.month.isin(sorted(sm.month.unique())[-6:])].diesel_price.mean())
    cand["litres_saved_yr"] = cand.litres * red * np.where(cand.config.eq("Grid + DG"), 0.55, 1.0)
    cand["saving_ngn_yr"] = cand.litres_saved_yr * fwd_price + 0.45 * 12 * 165_000 * np.where(cand.config.eq("Grid + DG"), 0.5, 1.0) - 1_200_000   # less solar/battery O&M
    cand["payback_yrs"] = cand.capex_ngn / cand.saving_ngn_yr
    ann = sum(1 / (1 + C.DISCOUNT_RATE) ** t for t in range(1, 9))
    cand["npv_ngn_8y"] = cand.saving_ngn_yr * ann - cand.capex_ngn
    cand = cand.sort_values("npv_ngn_8y", ascending=False)
    cand["rank"] = np.arange(1, len(cand) + 1)
    cand["cum_capex"] = cand.capex_ngn.cumsum(); cand["cum_npv"] = cand.npv_ngn_8y.cumsum(); cand["cum_litres"] = cand.litres_saved_yr.cumsum()
    W(cand, "hybrid_candidates")
    tr_state = tm[tm.month == lastm].merge(S[["site_id", "state"]], on="site_id").groupby("state").size() / S.groupby("state").size()
    npv_state = cand[cand.npv_ngn_8y > 0].groupby("state").agg(npv_sites=("site_id", "size"), npv_sum=("npv_ngn_8y", "sum"))
    stz2 = pd.read_csv(C.TABLES / "by_state.csv")
    stz2["tenancy_ratio"] = stz2.state.map(tr_state)
    stz2["npv_sites"] = stz2.state.map(npv_state.npv_sites).fillna(0); stz2["npv_sum"] = stz2.state.map(npv_state.npv_sum).fillna(0)
    stz2["unexpl_value_per_site_ltm"] = stz2.state.map(sm[sm.month.isin(sorted(sm.month.unique())[-12:])].assign(v=lambda q: q.unexplained_pos_l * q.diesel_price).groupby("state").v.sum()) / stz2.sites
    stz2["litres_per_site_month"] = stz2.litres / stz2.sites / 36
    stz2["avail_ltm"] = stz2.state.map(sm[sm.month.isin(sorted(sm.month.unique())[-12:])].groupby("state").availability_pct.mean())
    stz2["margin_ltm"] = stz2.state.map(sm[sm.month.isin(sorted(sm.month.unique())[-12:])].groupby("state").apply(lambda q: 100 * q.ebitda.sum() / q.revenue.sum(), include_groups=False))
    W(stz2, "by_state")
    # ---------------------------------------------------------------- sensitivity: next-12-month diesel bill by price
    ltm_l = float(sm[sm.month.isin(sorted(sm.month.unique())[-12:])].litres_invoiced.sum())
    ltm_rev_dsl = float(sm[sm.month.isin(sorted(sm.month.unique())[-12:])].rev_diesel_component.sum())
    ltm_price = float(sm[sm.month.isin(sorted(sm.month.unique())[-12:])].diesel_price.mean())
    sens = pd.DataFrame({"price": [1500, 2000, 2500, 3000]})
    sens["diesel_bill"] = ltm_l * sens.price * BULK_DISCOUNT
    sens["indexed_revenue"] = ltm_rev_dsl * sens.price * BULK_DISCOUNT / ltm_price
    sens["net_exposure"] = sens.diesel_bill - sens.indexed_revenue
    W(sens, "diesel_sensitivity")
    # ---------------------------------------------------------------- headline metrics
    l12 = sorted(sm.month.unique())[-12:]; p12 = sorted(sm.month.unique())[-24:-12]
    L, Pv = sm[sm.month.isin(l12)], sm[sm.month.isin(p12)]
    tl = tm[tm.month.isin(l12)]
    theft_val_l12 = float((L.unexplained_pos_l * L.diesel_price).sum())
    met = dict(
        sites=int(S.site_id.nunique()), states=int(S.state.nunique()), tenancies_now=int(tr.tenancies.iloc[-1]), tenancy_ratio_now=round(float(tr.tenancy_ratio.iloc[-1]), 3),
        tenancy_ratio_start=round(float(tr.tenancy_ratio.iloc[0]), 3), offgrid_share_pct=round(100 * S.power_config.str.contains("off-grid").mean(), 1),
        hybrid_share_end_pct=round(100 * (S.power_config.eq("Solar hybrid (off-grid)") | S.hybrid_conversion_date.notna()).mean(), 1),
        ltm=dict(revenue=float(L.revenue.sum()), ebitda=float(L.ebitda.sum()), ebitda_margin_pct=round(100 * float(L.ebitda.sum() / L.revenue.sum()), 2),
                 opex=float(L.opex_total.sum()), diesel_cost=float(L.diesel_cost.sum()), penalty=float(L.sla_penalty.sum()), litres=float(L.litres_invoiced.sum()),
                 litres_per_site_month=round(float(L.litres_invoiced.mean()), 1), availability_pct=round(float(L.availability_pct.mean()), 3),
                 breach_share_pct=round(100 * float(L.breach.mean()), 2), unexplained_litres=float(L.unexplained_pos_l.sum()), unexplained_value=theft_val_l12,
                 diesel_share_of_opex_pct=round(100 * float(L.diesel_cost.sum() / L.opex_total.sum()), 1), revenue_usd=float((L.revenue / L.fx).sum()),
                 diesel_index_recovery_pct=round(100 * float(L.rev_diesel_component.sum() / L.diesel_cost.sum()), 1), incidents=int(L.incidents_n.sum())),
        prior=dict(revenue=float(Pv.revenue.sum()), ebitda=float(Pv.ebitda.sum()), ebitda_margin_pct=round(100 * float(Pv.ebitda.sum() / Pv.revenue.sum()), 2),
                   availability_pct=round(float(Pv.availability_pct.mean()), 3), litres=float(Pv.litres_invoiced.sum()), penalty=float(Pv.sla_penalty.sum()),
                   diesel_cost=float(Pv.diesel_cost.sum()), unexplained_litres=float(Pv.unexplained_pos_l.sum())),
        full=dict(availability_pct=round(float(sm.availability_pct.mean()), 3), penalty=float(sm.sla_penalty.sum()), revenue=float(sm.revenue.sum()), litres=float(sm.litres_invoiced.sum())),
        fuel_model_coef=dict(per_dg_hour=round(float(coef[0]), 4), per_dg_hour_per_kw=round(float(coef[1]), 4), per_dg_hour_per_gen_year=round(float(coef[2]), 4)),
        hybrid=dict(converted_sites=int(len(conv)), measured_sites=int(len(did)), median_litre_reduction_pct=round(100 * red, 1),
                    candidates=int(len(cand)), top500_capex=float(cand.head(500).capex_ngn.sum()), top500_npv=float(cand.head(500).npv_ngn_8y.sum()),
                    top500_litres_yr=float(cand.head(500).litres_saved_yr.sum()), top500_median_payback=round(float(cand.head(500).payback_yrs.median()), 2),
                    positive_npv=int((cand.npv_ngn_8y > 0).sum()), fwd_price=round(fwd_price, 0)),
        sensitivity_per_100=round(float(ltm_l * 100 * BULK_DISCOUNT * (1 - ltm_rev_dsl / (ltm_l * ltm_price)))), ltm_months=[l12[0], l12[-1]],
        vacant_towers=int(len(vac)), vacant_opex_ltm=float(vac.opex_ltm.sum()),
        vendors_short=vend.sort_values("short_pct", ascending=False).head(2).vendor.tolist(),
        disclaimer=C.DISCLAIMER,
    )
    (C.OUT / "metrics.json").write_text(json.dumps(met, indent=2))
    sm.to_csv(C.PROC / "site_month_enriched.csv.gz", index=False)
    tm[["tenancy_id", "site_id", "tenant", "month", "revenue", "rev_usd_component", "rev_ngn_component", "rev_diesel_component", "availability_pct", "sla_credit_share", "sla_penalty"]].to_csv(C.PROC / "tenancy_month.csv.gz", index=False)
    print(json.dumps({k: v for k, v in met.items() if k not in ("disclaimer",)}, indent=1, default=str)[:3500])


if __name__ == "__main__":
    main()
