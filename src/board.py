"""Board-level analytics: site league tables, Pareto, tenancy economics, unit economics, collections and cash.

Collections (payment days by tenant) and sustaining capex are synthetic assumptions, documented in docs/methodology.md.
Writes reports/tables/board_*.csv and adds a 'board' block to reports/metrics.json.  Run:  python -m src.board
"""
import json

import numpy as np
import pandas as pd

from src import config as C

PAY_DAYS = {"MTN": 45, "Airtel": 55, "Globacom": 120, "T2": 150, "ISP / 5G": 80}   # mean days to pay (assumption)
SUSTAIN_CAPEX_PER_SITE_YR = 1_200_000                                               # ₦, illustrative


def site_2026():
    sm = pd.read_csv(C.PROC / "site_month_enriched.csv.gz")
    S = pd.read_csv(C.PROC / "sites.csv").set_index("site_id")
    l = sm[sm.month >= "2026-01"]
    g = l.groupby("site_id").agg(revenue=("revenue", "sum"), opex=("opex_total", "sum"), ebitda=("ebitda", "sum"), diesel=("diesel_cost", "sum"),
                                 credits=("sla_penalty", "sum"), security=("security_cost", "sum"), vandal=("vandalism_repair_cost", "sum"),
                                 litres=("litres_invoiced", "sum"), unexpl_l=("unexplained_pos_l", "sum"), fails=("dg_failures", "sum"),
                                 down=("down_h_chargeable", "sum"), hours=("hours_in_month", "sum"), incidents=("incidents_n", "sum"))
    last = l[l.month == "2026-12"].set_index("site_id")
    g["tenants"] = last.tenants_active.reindex(g.index).fillna(0).astype(int)
    g["config"] = last.config_now.reindex(g.index)
    for c in ("state", "zone", "area", "structure", "height_m"):
        g[c] = S[c].reindex(g.index)
    g["margin"] = 100 * g.ebitda / g.revenue.where(g.revenue > 0)
    g["avail"] = 100 * (1 - g.down / g.hours)
    g["diesel_pct_rev"] = 100 * g.diesel / g.revenue.where(g.revenue > 0)
    return g.reset_index(), sm


def driver(r):
    """Plain-English reason a weak site is weak, or what makes a strong one strong."""
    out = []
    if r.tenants <= 1: out.append("single tenant")
    if r.diesel_pct_rev > 60: out.append(f"diesel {r.diesel_pct_rev:.0f}% of revenue")
    if r.unexpl_l > 3000: out.append(f"{r.unexpl_l/1000:.1f}k L unexplained")
    if r.credits > 0.05 * max(r.revenue, 1): out.append("heavy SLA credits")
    if r.vandal + r.security > 0.15 * max(r.revenue, 1): out.append("security cost")
    if r.fails >= 3: out.append(f"{int(r.fails)} generator failures")
    return ", ".join(out[:3]) or "high diesel burn"


def strength(r):
    out = [f"{r.tenants} tenants"]
    if str(r.config).startswith("Solar"): out.append("solar hybrid")
    elif "Grid" in str(r.config): out.append("grid-connected")
    if r.avail >= 99.95: out.append("meets SLA")
    return ", ".join(out)


def main():
    g, sm = site_2026()
    T = C.TABLES
    keep = ["site_id", "state", "zone", "config", "tenants", "revenue", "opex", "ebitda", "margin", "avail", "litres", "unexpl_l", "credits"]
    top = g.sort_values("ebitda", ascending=False).head(15).copy(); top["why"] = top.apply(strength, axis=1)
    bot = g[g.revenue > 0].sort_values("ebitda").head(15).copy(); bot["why"] = bot.apply(driver, axis=1)
    top[keep + ["why"]].to_csv(T / "board_top_sites.csv", index=False); bot[keep + ["why"]].to_csv(T / "board_bottom_sites.csv", index=False)
    # Pareto of EBITDA across sites
    s = g.sort_values("ebitda", ascending=False).reset_index(drop=True)
    tot = s.ebitda.sum(); s["cum_share"] = 100 * s.ebitda.cumsum() / tot; s["site_pct"] = 100 * (s.index + 1) / len(s)
    par = s.iloc[np.unique(np.r_[np.linspace(0, len(s) - 1, 101).astype(int)])][["site_pct", "cum_share"]]
    par.to_csv(T / "board_pareto.csv", index=False)
    top20 = float(s.head(int(len(s) * .2)).ebitda.sum() / tot * 100)
    loss = g[g.ebitda < 0]
    # quartiles
    g["quartile"] = pd.qcut(g.ebitda.rank(method="first"), 4, labels=["Q4 (bottom 25%)", "Q3", "Q2", "Q1 (top 25%)"])
    q = g.groupby("quartile", observed=True).agg(sites=("site_id", "count"), ebitda=("ebitda", "sum"), revenue=("revenue", "sum"), tenants=("tenants", "mean"),
                                                 avail=("avail", "mean"), litres=("litres", "mean"),
                                                 diesel_only=("config", lambda x: 100 * (x == "DG only (off-grid)").mean())).iloc[::-1]
    q["ebitda_share"] = 100 * q.ebitda / tot; q["margin"] = 100 * q.ebitda / q.revenue; q["litres_month"] = q.litres / 12
    q.reset_index().to_csv(T / "board_quartiles.csv", index=False)
    # tenancy economics
    g["tband"] = g.tenants.clip(upper=4).map({0: "0 (empty)", 1: "1", 2: "2", 3: "3", 4: "4+"})
    te = g.groupby("tband").agg(sites=("site_id", "count"), revenue=("revenue", "sum"), opex=("opex", "sum"), ebitda=("ebitda", "sum")).reset_index()
    te["rev_tower_m"] = te.revenue / te.sites / 12; te["opex_tower_m"] = te.opex / te.sites / 12; te["margin"] = 100 * te.ebitda / te.revenue.where(te.revenue > 0)
    te.to_csv(T / "board_tenancy_economics.csv", index=False)
    # scatter sample: revenue vs opex per site
    rng = np.random.default_rng(C.SEED)
    samp = pd.concat([g.sample(900, random_state=C.SEED), top, bot]).drop_duplicates("site_id")
    samp[["site_id", "state", "revenue", "opex", "margin", "tenants"]].to_csv(T / "board_site_scatter.csv", index=False)
    # state league: ranks
    st = g.groupby(["state", "zone"]).agg(sites=("site_id", "count"), revenue=("revenue", "sum"), ebitda=("ebitda", "sum"), loss_sites=("ebitda", lambda x: int((x < 0).sum())),
                                          avail=("avail", "mean"), tenants=("tenants", "mean")).reset_index()
    st["margin"] = 100 * st.ebitda / st.revenue; st["rev_tower_m"] = st.revenue / st.sites / 12; st["ebitda_tower_m"] = st.ebitda / st.sites / 12
    st["loss_pct"] = 100 * st.loss_sites / st.sites
    st.sort_values("ebitda_tower_m", ascending=False).to_csv(T / "board_state_league.csv", index=False)
    # unit economics by month
    mac = pd.read_csv(C.PROC / "macro_monthly.csv").set_index("month")
    u = sm.groupby("month").agg(revenue=("revenue", "sum"), opex=("opex_total", "sum"), ebitda=("ebitda", "sum"), diesel=("diesel_cost", "sum"),
                                tenancies=("tenants_active", "sum"), towers=("site_id", "nunique"), credits=("sla_penalty", "sum")).reset_index()
    u["rev_tower"] = u.revenue / u.towers; u["opex_tower"] = u.opex / u.towers; u["ebitda_tower"] = u.ebitda / u.towers
    u["rev_tenancy"] = u.revenue / u.tenancies; u["diesel_tenancy"] = u.diesel / u.tenancies
    u["usd_ngn"] = u.month.map(mac.usd_ngn); u["revenue_usd"] = u.revenue / u.usd_ngn; u["ebitda_usd"] = u.ebitda / u.usd_ngn
    # capex: solar conversions in the month + sustaining capex
    S = pd.read_csv(C.PROC / "sites.csv", parse_dates=["hybrid_conversion_date"])
    conv = S.dropna(subset=["hybrid_conversion_date"]).copy(); conv["month"] = conv.hybrid_conversion_date.dt.strftime("%Y-%m")
    conv["capex"] = conv.solar_kwp * C.SOLAR_CAPEX_NGN_PER_KWP + conv.battery_kwh.fillna(0) * C.LITHIUM_CAPEX_NGN_PER_KWH + 8_000_000
    u["capex_solar"] = u.month.map(conv.groupby("month").capex.sum()).fillna(0)
    u["capex_sustain"] = u.towers * SUSTAIN_CAPEX_PER_SITE_YR / 12 * u.month.map(mac.ng_cpi_index) / 100
    # collections simulation by tenant
    tm = pd.read_csv(T / "fact_tenant_month.csv")
    months = sorted(tm.month.unique()); mi = {m: i for i, m in enumerate(months)}
    rows, aged = [], []
    for t, d in tm.groupby("tenant"):
        d = d.set_index("month").reindex(months)
        billed = (d.revenue - d.penalty).values
        coll = np.zeros(len(months) + 12)
        out_end = []
        for i, b in enumerate(billed):
            days = max(15, rng.normal(PAY_DAYS[t], PAY_DAYS[t] * .07))
            lag = days / 30.4
            k0 = int(np.floor(lag)); f = lag - k0
            coll[i + k0] += b * (1 - f); coll[i + k0 + 1] += b * f
        cum_b = np.cumsum(billed); cum_c = np.cumsum(coll[:len(months)])
        ar = cum_b - cum_c
        for i, m in enumerate(months):
            dso = ar[i] / (billed[max(0, i - 2):i + 1].sum() / (30.4 * len(billed[max(0, i - 2):i + 1])))
            rows.append(dict(tenant=t, month=m, billed=billed[i], collected=coll[i], receivable=ar[i], dso=dso))
        # ageing at Dec 2026: outstanding share of each recent invoice
        rem = ar[-1]; buckets = {"0-30 days": 0.0, "31-60 days": 0.0, "61-90 days": 0.0, "Over 90 days": 0.0}
        for j, age in enumerate(range(0, 12)):
            if rem <= 0: break
            amt = min(billed[-1 - j], rem); rem -= amt
            key = "0-30 days" if age == 0 else "31-60 days" if age == 1 else "61-90 days" if age == 2 else "Over 90 days"
            buckets[key] += amt
        aged.append(dict(tenant=t, **buckets))
    col = pd.DataFrame(rows); col.to_csv(T / "board_collections.csv", index=False)
    pd.DataFrame(aged).to_csv(T / "board_ageing.csv", index=False)
    cm = col.groupby("month")[["billed", "collected", "receivable"]].sum()
    u = u.merge(cm, left_on="month", right_index=True)
    u["cash_after_capex"] = u.collected - (u.opex + 0) - u.capex_solar - u.capex_sustain
    u.to_csv(T / "board_unit_economics.csv", index=False)
    l = u[u.month >= "2026-01"]; p = u[(u.month >= "2025-01") & (u.month < "2026-01")]
    dso26 = col[col.month == "2026-12"].set_index("tenant")
    share = tm[tm.month >= "2026-01"].groupby("tenant").revenue.sum(); share = 100 * share / share.sum()
    b = dict(top20_ebitda_share=top20, loss_sites=int(len(loss)), loss_value=float(loss.ebitda.sum()), profitable_pct=float(100 * (g.ebitda > 0).mean()),
             median_site_margin=float(g.margin.median()), sites=int(len(g)),
             rev_tower_month=float(l.revenue.sum() / l.towers.mean() / 12), opex_tower_month=float(l.opex.sum() / l.towers.mean() / 12),
             ebitda_tower_month=float(l.ebitda.sum() / l.towers.mean() / 12), rev_tenancy_month=float(l.revenue.sum() / l.tenancies.sum()),
             rev_tower_month_prior=float(p.revenue.sum() / p.towers.mean() / 12), ebitda_tower_month_prior=float(p.ebitda.sum() / p.towers.mean() / 12),
             cash_conversion_pct=float(100 * l.collected.sum() / l.billed.sum()), receivable_end=float(u.receivable.iloc[-1]),
             dso_network=float(u.receivable.iloc[-1] / (u.billed.tail(3).sum() / 91.3)), dso_by_tenant={k: float(v) for k, v in dso26.dso.items()},
             capex_2026=float(l.capex_solar.sum() + l.capex_sustain.sum()), cash_after_capex_2026=float(l.cash_after_capex.sum()),
             revenue_usd_2026=float(l.revenue_usd.sum()), revenue_usd_2025=float(p.revenue_usd.sum()), ebitda_usd_2026=float(l.ebitda_usd.sum()),
             mtn_airtel_share=float(share.get("MTN", 0) + share.get("Airtel", 0)),
             pay_days=PAY_DAYS, sustain_capex=SUSTAIN_CAPEX_PER_SITE_YR)
    m = json.loads((C.OUT / "metrics.json").read_text()); m["board"] = b
    (C.OUT / "metrics.json").write_text(json.dumps(m, indent=1, ensure_ascii=False))
    print(json.dumps({k: (round(v, 2) if isinstance(v, float) else v) for k, v in b.items() if not isinstance(v, dict)}, indent=0))
    print("DSO", {k: round(v) for k, v in b["dso_by_tenant"].items()})


if __name__ == "__main__":
    main()
