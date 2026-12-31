"""Build the 2-page A4 executive summary PDF (HTML rendered by headless Chrome).

Every number is read from reports/metrics.json, reports/model_metrics.json or reports/tables/*.csv;
maps come from src.build_maps. Run:  python -m src.build_pdf
"""
import asyncio
import json

import pandas as pd
from playwright.async_api import async_playwright

from src import config as C

M = json.loads((C.OUT / "metrics.json").read_text())
MM = json.loads((C.OUT / "model_metrics.json").read_text())
T = lambda n: pd.read_csv(C.TABLES / f"{n}.csv")
MAP = lambda k: f"file://{C.FIG}/maps/{k}.png"
bn = lambda v: f"₦{v/1e9:,.1f}bn" if abs(v) < 1e11 else f"₦{v/1e9:,.0f}bn"


def html():
    L, P, Hy, B = M["ltm"], M["prior"], M["hybrid"], M["board"]
    gf = MM["gen_failure"]["results"]["Gradient boosting"]; th = MM["theft"]["results"]["Engineering rule: >12% and >80 L unexplained (recommended)"]
    st = T("by_state").sort_values("margin_ltm"); gb = T("genfail_by_pm_band"); fc = T("forecast_metrics"); vd = T("vendor_shortfill").set_index("vendor")
    rows = "".join(f"<tr><td>{r.state}</td><td>{r.zone}</td><td class=r>{r.margin_ltm:.1f}%</td><td class=r>{r.avail_ltm:.2f}%</td><td class=r>{r.litres_per_site_month:,.0f}</td><td class=r>{r.vandal_per100:.0f}</td></tr>" for r in st.head(3).itertuples())
    B = M["board"]; tp = T("board_top_sites").head(3); bt = T("board_bottom_sites").head(3)
    sites = "".join(f"<tr><td>{r.site_id}</td><td>{r.state}</td><td class=r>{r.tenants}</td><td class=r style='color:{'#E11D48' if r.ebitda < 0 else '#2A0E5E'}'>₦{r.ebitda/1e6:,.1f}m</td><td class=r>{r.margin:.0f}%</td><td>{r.why}</td></tr>" for r in pd.concat([tp, bt]).itertuples())
    css = """*{box-sizing:border-box}body{margin:0;font-family:'DM Sans',Arial,sans-serif;color:#2B1B47;font-size:10pt;line-height:1.45}
    .pg{height:297mm;padding:14mm 14mm 12mm;position:relative;page-break-after:always}
    .top{display:flex;justify-content:space-between;align-items:flex-start;gap:12pt}.k{display:inline-block;background:#FCE7F3;color:#BE185D;font-weight:700;font-size:7.5pt;letter-spacing:1pt;border-radius:20pt;padding:3pt 9pt}
    h1{font-family:Poppins,sans-serif;font-size:21pt;line-height:1.12;margin:7pt 0 3pt;color:#2A0E5E}.sub{color:#6E6487;margin:0}
    .me{display:flex;gap:8pt;align-items:center;background:#F5F0FD;border-radius:12pt;padding:6pt 11pt 6pt 6pt;flex:none}.av{width:26pt;height:26pt;border-radius:8pt;background:linear-gradient(135deg,#EC4899,#7C3AED);color:#fff;font:800 9pt Poppins;display:grid;place-items:center}
    .me small{display:block;font-size:6pt;letter-spacing:1pt;color:#9A8DB6;font-weight:700}.me b{font:700 9.5pt Poppins;color:#2A0E5E}
    .kp{display:grid;grid-template-columns:repeat(4,1fr);gap:7pt;margin:11pt 0}.kp div{background:#F5F0FD;border-radius:10pt;padding:8pt 10pt}.kp b{display:block;font:800 15pt Poppins;color:#2A0E5E}.kp span{font-size:8pt;color:#6E6487}
    .kp div.pk b{color:#DB2777}h2{font:700 11.5pt Poppins;color:#2A0E5E;margin:11pt 0 5pt}ul{margin:0;padding-left:13pt}li{margin-bottom:3.5pt}
    .two{display:grid;grid-template-columns:1fr 1fr;gap:12pt}.map img{width:100%}.cap{font-size:7.5pt;color:#6E6487}
    table{width:100%;border-collapse:separate;border-spacing:0 2pt;font-size:8.5pt}th{background:#2A0E5E;color:#fff;text-align:left;padding:3.5pt 5pt;font-weight:700}th.r,td.r{text-align:right}td{padding:3.5pt 5pt;background:#F5F0FD}
    .box{background:#2A0E5E;color:#F5EFFF;border-radius:12pt;padding:10pt 12pt}.box b{color:#FBCFE8}.ft{position:absolute;left:14mm;right:14mm;bottom:8mm;display:flex;justify-content:space-between;font-size:7.5pt;color:#9A8DB6}"""
    ft = lambda n: f'<div class="ft"><span>Fictional company · synthetic site data anchored to NBS, CBN and NCC figures · boundaries: geoBoundaries / GRID3, CC BY 4.0</span><span>{n} / 2</span></div>'
    p1 = f"""<div class="pg"><div class="top"><div><span class="k">TOWERSIGHT · EXECUTIVE SUMMARY</span><h1>Protecting tower margin against diesel, theft and downtime</h1>
    <p class="sub">Novacrest Towers Nigeria (fictional) · 5,000 sites in 36 states and the FCT · Jan 2024 – Dec 2026 · figures are 2026 unless stated</p></div>
    <div class="me"><div class="av">OO</div><div><small>DESIGNED &amp; BUILT BY</small><b>Olumuyiwa Ayomide Olorunfemi</b></div></div></div>
    <div class="kp"><div><b>{bn(L['revenue'])}</b><span>lease revenue, +{100*(L['revenue']/P['revenue']-1):.1f}% on 2025</span></div><div><b>{L['ebitda_margin_pct']:.1f}%</b><span>EBITDA margin (2025: {P['ebitda_margin_pct']:.1f}%)</span></div>
    <div class="pk"><b>{bn(L['diesel_cost'])}</b><span>diesel, {L['diesel_share_of_opex_pct']:.0f}% of site opex</span></div><div class="pk"><b>{L['availability_pct']:.2f}%</b><span>availability vs 99.95% SLA · {bn(L['penalty'])} credits</span></div></div>
    <div class="two"><div class="map"><img src="{MAP('margin')}"><div class="cap">EBITDA margin by state, 2026 · darker = lower margin</div></div>
    <div><h2 style="margin-top:0">Key findings</h2><ul>
    <li><b>Diesel took the margin gain.</b> NBS diesel rose from ₦1,362/L (Jan) to ₦3,277/L (May 2026). The diesel-indexed fee recovers {L['diesel_index_recovery_pct']:.0f}%, so each ₦100/L costs ≈ ₦{M['sensitivity_per_100']/1e9:.2f}bn a year.</li>
    <li><b>Fuel leakage:</b> {L['unexplained_litres']/1e6:.2f}m litres ({bn(L['unexplained_value'])}) burned beyond what run-hours explain. Vendors F and C short-fill {vd.loc['Vendor F'].short_pct:.1f}% and {vd.loc['Vendor C'].short_pct:.1f}%.</li>
    <li><b>SLA:</b> {L['breach_share_pct']:.1f}% of site-months fell below 99.95%. Theft and generator failure drive the chargeable downtime.</li>
    <li><b>Security:</b> theft, vandalism and access denial cluster in Borno, Zamfara and the Niger Delta states.</li>
    <li><b>Solar works:</b> {Hy['converted_sites']} converted sites cut diesel a median {Hy['median_litre_reduction_pct']:.0f}% against diesel-only peers.</li></ul></div></div>
    <h2>Lowest-margin states</h2><table><tr><th>State</th><th>Zone</th><th class=r>Margin</th><th class=r>Availability</th><th class=r>Litres / site / month</th><th class=r>Security incidents / 100 sites / yr</th></tr>{rows}</table>
    <h2>Best and worst sites, 2026 (EBITDA)</h2><table><tr><th>Site</th><th>State</th><th class=r>Tenants</th><th class=r>EBITDA</th><th class=r>Margin</th><th>Why</th></tr>{sites}</table>
{ft(1)}</div>"""
    p2 = f"""<div class="pg"><div class="two"><div><h2 style="margin-top:0">What I recommend (90 days)</h2><ul>
    <li><b>Days 0–30, stop the leaks:</b> audit the flagged sites (the rule catches {100*th['litres_caught_share']:.0f}% of stolen litres at {100*th['precision']:.0f}% precision); sensor-verified delivery for vendors F and C; weekly generator watch-list.</li>
    <li><b>Days 31–60, protect uptime:</b> guards and alarms in the top security states; spares for generator and rectifier faults; access agreements with communities and landlords.</li>
    <li><b>Days 61–90, invest:</b> first solar tranche from the top-500 list ({bn(Hy['top500_capex'])} capex, {bn(Hy['top500_npv'])} 8-year NPV at 22%, median payback {Hy['top500_median_payback']:.1f} years at ₦{Hy['fwd_price']:,.0f}/L); market single-tenant towers ≥ 30 m; decide on {M['vacant_towers']} empty towers.</li></ul>
    <h2>Board KPIs</h2><ul><li>Top 20% of sites earn {B['top20_ebitda_share']:.0f}% of EBITDA; {B['loss_sites']} sites lose money. EBITDA per tower per month ₦{B['ebitda_tower_month']/1e6:.1f}m (revenue ₦{B['rev_tower_month']/1e6:.1f}m).</li><li>DSO {B['dso_network']:.0f} days (Globacom {B['dso_by_tenant']['Globacom']:.0f}, T2 {B['dso_by_tenant']['T2']:.0f}); cash conversion {B['cash_conversion_pct']:.1f}%; MTN + Airtel {B['mtn_airtel_share']:.0f}% of revenue.</li></ul><h2>Models, tested on unseen months</h2><ul><li>Generator failure next month: ROC-AUC {gf['roc_auc']:.2f}; the riskiest 10% of sites hold {100*gf['recall_top10']:.0f}% of failures ({gf['lift_top10']:.1f}× lift). Sites with under half of due services done fail {100*gb.failure_rate.iloc[0]:.1f}% of months vs {100*gb.failure_rate.iloc[-1]:.1f}% on schedule.</li>
    <li>Zone diesel demand, Jul – Dec 2026: MAPE {fc.MAPE.iloc[0]:.2f}% vs {fc.MAPE.iloc[2]:.2f}% (same month last year) and {fc.MAPE.iloc[1]:.2f}% (last month).</li>
    <li>Fuel theft: a transparent engineering rule beat Isolation Forest on stolen litres caught, so the rule is the recommendation.</li></ul></div>
    <div class="map"><img src="{MAP('solar')}"><div class="cap">Sites where solar pays back (positive 8-year NPV), by state</div><img src="{MAP('security')}" style="margin-top:8pt"><div class="cap">Theft, vandalism and access denial per 100 sites per year</div></div></div>
    <h2>Method and limits</h2><ul><li>Daily simulation of 5,000 sites × 1,096 days (grid, solar, battery, generator, fuel, theft, wear), with planted data defects that cleaning catches ({100*T('dq_detection_recall').detected.clip(upper=T('dq_detection_recall').injected).sum()/T('dq_detection_recall').injected.sum():.2f}% found). SQL KPIs are cross-checked against pandas.</li>
    <li>Diesel prices: NBS Diesel Price Watch to May 2026; Jun – Dec 2026 use market-tracker prices because NBS had not published them. FX: CBN official rate.</li>
    <li>Unit costs, fees and SLA bands are illustrative. Results show method, not any real company's performance.</li></ul>
    <div class="box" style="margin-top:12pt"><b>Links</b><br>Live dashboard: {C.LIVE_URL}<br>Code, data, SQL, models, deck and Power BI project: {C.REPO_URL}</div>{ft(2)}</div>"""
    return f'<html><head><meta charset="utf-8"><style>{css}@page{{size:A4;margin:0}}</style></head><body>{p1}{p2}</body></html>'


async def render(out):
    tmp = C.OUT / "_summary.html"; tmp.write_text(html())
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg = await b.new_page(); await pg.goto(f"file://{tmp}"); await pg.wait_for_timeout(800)
        await pg.pdf(path=str(out), format="A4", print_background=True); await b.close()
    tmp.unlink()


def main():
    out = C.OUT / "TowerSight_Executive_Summary.pdf"; asyncio.run(render(out)); print("pdf:", out)


if __name__ == "__main__":
    main()
