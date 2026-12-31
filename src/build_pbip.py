"""Generate the Power BI Project (powerbi/TowerSight.pbip): semantic model + 8-page report.

* Data is embedded in each Power Query (M) expression as base64 raw-deflate CSV, so no file paths are needed.
* model.bim uses compatibilityLevel 1550; report.json is the legacy format with visualContainers,
  with a base theme (StaticResources/SharedResources/BaseThemes) and a custom theme (RegisteredResources).
Open: extract the zip fully, double-click TowerSight.pbip, click Refresh.  Run:  python -m src.build_pbip
"""
import base64
import io
import json
import shutil
import zlib

import pandas as pd

from src import config as C
from src.pbi_primitives import Z, agg, col, color, container, lit, mea, slicer, textbox, visual

OUT = C.ROOT / "powerbi"
NAME = "TowerSight"
AUTHOR = C.AUTHOR
PINK, PLUM, MUT, BG = "#DB2777", "#2A0E5E", "#6E6487", "#F5F0FD"
W, H = 1280, 720
PROC = C.ROOT / "data" / "processed"

THEME = {
    "name": "TowerSight - Plum and Pink",
    "dataColors": ["#7C3AED", "#EC4899", "#D97706", "#0284C7", "#16A34A", "#2A0E5E", "#C4B5FD", "#E11D48"],
    "background": "#FFFFFF", "foreground": "#2A0E5E", "tableAccent": "#DB2777",
    "good": "#16A34A", "neutral": "#D97706", "bad": "#E11D48", "maximum": "#4C1D95", "center": "#EC4899", "minimum": "#FCE7F3",
    "textClasses": {"label": {"fontFace": "Segoe UI", "fontSize": 10, "color": "#3B2A5A"},
                    "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": "#2A0E5E"},
                    "header": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": "#2A0E5E"},
                    "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 26, "color": "#2A0E5E"}},
    "visualStyles": {"*": {"*": {"border": [{"show": False}], "dropShadow": [{"show": False}],
                                  "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}]}}},
}


def frames():
    T = lambda n: pd.read_csv(C.TABLES / f"{n}.csv")
    S = pd.read_csv(PROC / "sites.csv")[["site_id", "state", "zone", "area", "structure", "height_m", "power_config", "diesel_vendor", "lat", "lon"]]
    st = T("by_state").merge(pd.read_csv(C.TABLES / "genfail_by_state.csv")[["state", "mean_risk"]], on="state", how="left")
    st["location"] = st.state.replace({"FCT": "Federal Capital Territory"}) + ", Nigeria"; st["country"] = "Nigeria"
    st = st[["state", "location", "country", "zone", "sites", "margin_ltm", "avail_ltm", "litres_per_site_month", "unexpl_value_per_site_ltm",
             "vandal_per100", "tenancy_ratio", "npv_sites", "mean_risk", "avg_grid_hours_per_day", "security_risk"]]
    sm = pd.read_csv(PROC / "site_month_enriched.csv.gz")
    sm["month_date"] = pd.to_datetime(sm.month + "-01").dt.date
    sm["unexplained_value"] = sm.unexplained_pos_l * sm.diesel_price
    keep = ["site_id", "month_date", "config_now", "tenants_active", "revenue", "sla_penalty", "opex_total", "ebitda", "diesel_cost", "grid_cost",
            "maintenance_cost", "security_cost", "vandalism_repair_cost", "site_rent_cost", "levies_insurance_cost", "rev_usd_component", "rev_ngn_component",
            "rev_diesel_component", "litres_invoiced", "litres_used", "litres_expected", "unexplained_pos_l", "unexplained_value", "flag_unexplained",
            "grid_hours", "solar_hours", "battery_hours", "dg_run_hours", "down_h_chargeable", "down_h_excluded", "hours_in_month", "breach", "incidents_n", "dg_failures"]
    sm = sm[keep].copy()
    for c in sm.columns:
        if pd.api.types.is_float_dtype(sm[c]): sm[c] = sm[c].round(2)
    for c in ("breach", "flag_unexplained"):
        sm[c] = sm[c].astype(int)
    inc = pd.read_csv(PROC / "incidents.csv.gz", parse_dates=["start_time"])
    inc["incident_date"] = inc.start_time.dt.date; inc["duration_h"] = inc.duration_h.round(2)
    inc = inc[["incident_id", "site_id", "incident_date", "root_cause", "duration_h", "affects_power", "sla_chargeable"]]
    tm = T("fact_tenant_month"); tm["month_date"] = pd.to_datetime(tm.month + "-01").dt.date; tm = tm.drop(columns="month")
    nw = T("network_month")[["month", "diesel_ngn_per_litre", "diesel_source", "usd_ngn"]]; nw["month_date"] = pd.to_datetime(nw.month + "-01").dt.date; nw = nw.drop(columns="month")
    hc = T("hybrid_candidates")[["rank", "site_id", "state", "zone", "config", "litres_saved_yr", "saving_ngn_yr", "capex_ngn", "payback_yrs", "npv_ngn_8y", "cum_npv"]]
    return {
        "Sites": (S, []), "States": (st, []), "SiteMonth": (sm, ["month_date"]), "Incidents": (inc, ["incident_date"]),
        "TenantMonth": (tm, ["month_date"]), "DieselPrice": (nw, ["month_date"]), "VendorShortfill": (T("vendor_shortfill"), []),
        "FuelInvestigation": (T("fuel_site_ranking_6m"), []), "HybridCandidates": (hc, []), "HybridEventStudy": (T("hybrid_event_study"), []),
        "GenfailByPM": (T("genfail_by_pm_band"), []), "GenfailWatchlist": (T("genfail_watchlist"), []), "GenfailModels": (T("genfail_model_comparison"), []),
        "TheftModels": (T("theft_model_comparison"), []), "ForecastMetrics": (T("forecast_metrics"), []), "RootCauses": (T("root_causes"), []),
        "ColocationTargets": (T("colocation_opportunities"), []), "DQDetection": (T("dq_detection_recall"), []),
        "SiteLeague": (pd.concat([T("board_top_sites").assign(group="Top 15"), T("board_bottom_sites").assign(group="Bottom 15")]), []),
        "Collections": (T("board_collections"), []), "UnitEconomics": (T("board_unit_economics"), []), "Ageing": (T("board_ageing"), []),
    }


def col_types(df, dates):
    out = []
    for c in df.columns:
        if c in dates: out.append((c, "dateTime", "type date"))
        elif pd.api.types.is_bool_dtype(df[c]): out.append((c, "boolean", "type logical"))
        elif pd.api.types.is_integer_dtype(df[c]): out.append((c, "int64", "Int64.Type"))
        elif pd.api.types.is_float_dtype(df[c]): out.append((c, "double", "type number"))
        else: out.append((c, "string", "type text"))
    return out


def table_def(name, df, dates):
    ct = col_types(df, dates)
    types = ", ".join(f'{{"{c}", {m}}}' for c, _, m in ct)
    buf = io.StringIO(); df.to_csv(buf, index=False)
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    b64 = base64.b64encode(co.compress(buf.getvalue().encode("utf-8")) + co.flush()).decode()
    m = ["let",
         f'    Source = Csv.Document(Binary.Decompress(Binary.FromText("{b64}", BinaryEncoding.Base64), Compression.Deflate), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
         '    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
         f'    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")', "in", "    Typed"]
    cols = []
    for c, t, _ in ct:
        d = dict(name=c, dataType=t, sourceColumn=c, summarizeBy="sum" if t in ("double", "int64") and not c.endswith("_id") and c not in ("rank", "lat", "lon", "height_m") else "none")
        if name == "States" and c == "location": d["dataCategory"] = "Place"
        if name == "States" and c == "country": d["dataCategory"] = "Country"
        if c == "lat": d["dataCategory"] = "Latitude"
        if c == "lon": d["dataCategory"] = "Longitude"
        cols.append(d)
    return dict(name=name, columns=cols, partitions=[dict(name=f"{name}-p", mode="import", source=dict(type="m", expression=m))])


MEASURES = [
    ("Lease Revenue", "SUM ( SiteMonth[revenue] )", "\"₦\"#,0,,,\"bn\""),
    ("EBITDA", "SUM ( SiteMonth[ebitda] )", "\"₦\"#,0,,,\"bn\""),
    ("EBITDA Margin", "DIVIDE ( [EBITDA], [Lease Revenue] )", "0.0%"),
    ("Site Opex", "SUM ( SiteMonth[opex_total] )", "\"₦\"#,0,,,\"bn\""),
    ("Diesel Cost", "SUM ( SiteMonth[diesel_cost] )", "\"₦\"#,0,,,\"bn\""),
    ("Diesel Share of Opex", "DIVIDE ( [Diesel Cost], [Site Opex] )", "0.0%"),
    ("Diesel Index Recovery", "DIVIDE ( SUM ( SiteMonth[rev_diesel_component] ), [Diesel Cost] )", "0.0%"),
    ("SLA Credits", "SUM ( SiteMonth[sla_penalty] )", "\"₦\"#,0.0,,,\"bn\""),
    ("Availability", "1 - DIVIDE ( SUM ( SiteMonth[down_h_chargeable] ), SUM ( SiteMonth[hours_in_month] ) )", "0.00%"),
    ("Site-Months", "COUNTROWS ( SiteMonth )", "#,0"),
    ("SLA Breach Share", "DIVIDE ( SUM ( SiteMonth[breach] ), [Site-Months] )", "0.0%"),
    ("Litres Invoiced", "SUM ( SiteMonth[litres_invoiced] )", "#,0"),
    ("Litres per Site-Month", "DIVIDE ( [Litres Invoiced], [Site-Months] )", "#,0"),
    ("Unexplained Litres", "SUM ( SiteMonth[unexplained_pos_l] )", "#,0"),
    ("Unexplained Diesel Value", "SUM ( SiteMonth[unexplained_value] )", "\"₦\"#,0.0,,,\"bn\""),
    ("Flagged Site-Months", "SUM ( SiteMonth[flag_unexplained] )", "#,0"),
    ("Generator Share of Hours", "DIVIDE ( SUM ( SiteMonth[dg_run_hours] ), SUM ( SiteMonth[dg_run_hours] ) + SUM ( SiteMonth[grid_hours] ) + SUM ( SiteMonth[solar_hours] ) + SUM ( SiteMonth[battery_hours] ) )", "0.0%"),
    ("Incidents", "COUNTROWS ( Incidents )", "#,0"),
    ("Downtime Hours", "SUM ( Incidents[duration_h] )", "#,0"),
    ("Generator Failures", "SUM ( SiteMonth[dg_failures] )", "#,0"),
    ("Tenant Revenue", "SUM ( TenantMonth[revenue] )", "\"₦\"#,0,,,\"bn\""),
    ("Tenant Credits", "SUM ( TenantMonth[penalty] )", "\"₦\"#,0.0,,,\"bn\""),
    ("Credits % of Fees", "DIVIDE ( [Tenant Credits], [Tenant Revenue] )", "0.00%"),
    ("Avg Diesel Price", "AVERAGE ( DieselPrice[diesel_ngn_per_litre] )", "\"₦\"#,0"),
]
RELS = [("SiteMonth", "site_id", "Sites", "site_id"), ("Incidents", "site_id", "Sites", "site_id"), ("Sites", "state", "States", "state"),
        ("SiteMonth", "month_date", "DimDate", "Date"), ("Incidents", "incident_date", "DimDate", "Date"), ("TenantMonth", "month_date", "DimDate", "Date"),
        ("DieselPrice", "month_date", "DimDate", "Date")]

M_ = "_Measures"
PAGES = []


def card(m, title, hero=False):
    o = {"labels": [{"properties": {"color": color("#FFFFFF" if hero else PLUM), "fontSize": lit("24D")}}],
         "categoryLabels": [{"properties": {"show": lit("false")}}]}
    return visual("card", {"Values": [m]}, title, bg=PLUM if hero else "#FFFFFF", objects=o, title_color="#FBCFE8" if hero else MUT)


def statemap(m, title):
    return visual("map", {"Category": [col("States", "location")], "Size": [m]}, title)


def page(title, sub, visuals, slicers=True):
    vcs = [container(16, 8, 820, 40, textbox([[(title, 22, True, PLUM)]])),
           container(16, 46, 860, 30, textbox([[(sub, 10, False, MUT)]]))]
    if slicers:
        vcs += [container(900, 10, 176, 60, slicer(col("Sites", "zone"), "Zone")),
                container(1088, 10, 176, 60, slicer(col("DimDate", "Year"), "Year"))]
    vcs += [container(*pos, sv) for pos, sv in visuals]
    vcs.append(container(16, 694, 660, 22, textbox([[("Built by  ", 8, False, MUT), (AUTHOR, 9, True, PINK)]])))
    vcs.append(container(700, 694, 564, 22, textbox([[("Novacrest Towers Nigeria is fictional · site data synthetic", 8, False, MUT)]])))
    PAGES.append((title, vcs))


def cards4(items):
    return [((16 + i * 316, 84, 304, 108), card(m, t, hero=(i == 0))) for i, (m, t) in enumerate(items)]


def tbl(fields, title):
    return visual("tableEx", {"Values": fields}, title, bg="#FFFFFF")


def build_pages():
    Z[0] = 0; PAGES.clear()
    page("Command Centre", "Is the tower business making money, and where is it leaking?",
         cards4([(mea(M_, "Lease Revenue"), "Lease revenue"), (mea(M_, "EBITDA Margin"), "EBITDA margin"),
                 (mea(M_, "Availability"), "Power availability (SLA 99.95%)"), (mea(M_, "SLA Credits"), "SLA credits")]) + [
            ((16, 204, 520, 484), statemap(mea(M_, "EBITDA"), "EBITDA by state (bubble size)")),
            ((548, 204, 716, 236), visual("lineChart", {"Category": [col("DimDate", "Month")], "Y": [mea(M_, "Lease Revenue"), mea(M_, "Site Opex")]}, "Revenue vs site opex by month")),
            ((548, 452, 716, 236), tbl([col("Sites", "zone"), mea(M_, "Lease Revenue"), mea(M_, "EBITDA Margin"), mea(M_, "Availability"), mea(M_, "SLA Credits"), mea(M_, "Litres per Site-Month")], "Zone scoreboard"))])
    page("Energy & Diesel", "Where power comes from and what diesel costs",
         cards4([(mea(M_, "Diesel Cost"), "Diesel cost"), (mea(M_, "Diesel Share of Opex"), "Diesel share of site opex"),
                 (mea(M_, "Generator Share of Hours"), "Hours on generator"), (mea(M_, "Diesel Index Recovery"), "Diesel-index recovery")]) + [
            ((16, 204, 820, 236), visual("lineChart", {"Category": [col("DimDate", "Month")], "Y": [mea(M_, "Avg Diesel Price")]}, "Diesel retail price, ₦/L (NBS to May 2026; market trackers after)")),
            ((848, 204, 416, 236), visual("clusteredBarChart", {"Category": [col("SiteMonth", "config_now")], "Y": [mea(M_, "Litres per Site-Month")]}, "Litres per site-month by power set-up")),
            ((16, 452, 620, 236), statemap(mea(M_, "Litres per Site-Month"), "Litres per site-month by state")),
            ((648, 452, 616, 236), visual("columnChart", {"Category": [col("DimDate", "Month")], "Y": [mea(M_, "Diesel Cost")]}, "Monthly diesel bill"))])
    page("Fuel Integrity", "Litres generators should have burned vs what tanks show",
         cards4([(mea(M_, "Unexplained Litres"), "Unexplained litres"), (mea(M_, "Unexplained Diesel Value"), "Value at prices paid"),
                 (mea(M_, "Flagged Site-Months"), "Site-months flagged"), (mea(M_, "Litres Invoiced"), "Litres invoiced")]) + [
            ((16, 204, 520, 484), statemap(mea(M_, "Unexplained Diesel Value"), "Unexplained diesel value by state")),
            ((548, 204, 716, 236), visual("clusteredBarChart", {"Category": [col("VendorShortfill", "vendor")], "Y": [agg("VendorShortfill", "short_pct", "avg")]}, "Short-fill % by vendor")),
            ((548, 452, 716, 236), tbl([col("FuelInvestigation", "site_id"), col("FuelInvestigation", "state"), col("FuelInvestigation", "vendor"),
                                        agg("FuelInvestigation", "unexplained_pct", "avg"), agg("FuelInvestigation", "unexplained_l", "sum"), agg("FuelInvestigation", "value_ngn", "sum")], "Fuel investigation list (last 6 months)"))])
    page("Uptime & SLA", "Availability against the 99.95% SLA and the credits it costs",
         cards4([(mea(M_, "Availability"), "Power availability"), (mea(M_, "SLA Breach Share"), "Site-months below SLA"),
                 (mea(M_, "SLA Credits"), "Service credits"), (mea(M_, "Site-Months"), "Site-months")]) + [
            ((16, 204, 820, 236), visual("lineChart", {"Category": [col("DimDate", "Month")], "Y": [mea(M_, "Availability")]}, "Monthly availability")),
            ((848, 204, 416, 236), visual("clusteredBarChart", {"Category": [col("TenantMonth", "tenant")], "Y": [mea(M_, "Tenant Credits")]}, "Service credits by tenant")),
            ((16, 452, 620, 236), statemap(mea(M_, "SLA Credits"), "SLA credits by state")),
            ((648, 452, 616, 236), tbl([col("TenantMonth", "tenant"), mea(M_, "Tenant Revenue"), mea(M_, "Tenant Credits"), mea(M_, "Credits % of Fees")], "Credits as a share of fees"))])
    page("Outages & Security", "Why sites go down, separating towerco faults from third-party events",
         cards4([(mea(M_, "Incidents"), "Incidents"), (mea(M_, "Downtime Hours"), "Downtime hours"),
                 (mea(M_, "Generator Failures"), "Generator failures"), (mea(M_, "Site-Months"), "Site-months")]) + [
            ((16, 204, 620, 484), visual("clusteredBarChart", {"Category": [col("Incidents", "root_cause")], "Y": [mea(M_, "Downtime Hours")]}, "Downtime hours by root cause")),
            ((648, 204, 616, 236), visual("columnChart", {"Category": [col("DimDate", "Month")], "Y": [mea(M_, "Incidents")]}, "Incidents by month")),
            ((648, 452, 616, 236), statemap(agg("States", "vandal_per100", "avg"), "Theft, vandalism & access denial per 100 sites/yr"))])
    page("Tenancy & Revenue", "Tenants, colocation and the USD / NGN / diesel fee mix",
         cards4([(mea(M_, "Tenant Revenue"), "Lease revenue"), (mea(M_, "EBITDA Margin"), "EBITDA margin"),
                 (agg("States", "tenancy_ratio", "avg"), "Avg tenancy ratio (state mean)"), (mea(M_, "Tenant Credits"), "Credits paid")]) + [
            ((16, 204, 820, 236), visual("columnChart", {"Category": [col("DimDate", "Month")], "Y": [agg("SiteMonth", "rev_usd_component", "sum"), agg("SiteMonth", "rev_ngn_component", "sum"), agg("SiteMonth", "rev_diesel_component", "sum")]}, "Revenue by contract component")),
            ((848, 204, 416, 236), visual("donutChart", {"Category": [col("TenantMonth", "tenant")], "Y": [mea(M_, "Tenant Revenue")]}, "Revenue by tenant")),
            ((16, 452, 1248, 236), tbl([col("ColocationTargets", "site_id"), col("ColocationTargets", "state"), col("ColocationTargets", "structure"), agg("ColocationTargets", "height_m", "max"),
                                        col("ColocationTargets", "config"), agg("ColocationTargets", "revenue", "sum"), agg("ColocationTargets", "ebitda_margin_pct", "avg")], "Colocation targets: single tenant, ≥ 30 m, demand states"))])
    page("Site League & Cash", "Best and worst sites, unit economics per tower and collections by tenant", [
        ((16, 84, 820, 300), tbl([col("SiteLeague", "group"), col("SiteLeague", "site_id"), col("SiteLeague", "state"), agg("SiteLeague", "tenants", "max"),
                                  agg("SiteLeague", "ebitda", "sum"), agg("SiteLeague", "margin", "avg"), col("SiteLeague", "why")], "Top and bottom 15 sites by 2026 EBITDA")),
        ((848, 84, 416, 300), visual("clusteredBarChart", {"Category": [col("Collections", "tenant")], "Y": [agg("Collections", "receivable", "max")]}, "Peak receivable by tenant")),
        ((16, 396, 820, 292), visual("lineChart", {"Category": [col("UnitEconomics", "month")], "Y": [agg("UnitEconomics", "rev_tower", "avg"), agg("UnitEconomics", "opex_tower", "avg"), agg("UnitEconomics", "ebitda_tower", "avg")]}, "Revenue, opex and EBITDA per tower per month")),
        ((848, 396, 416, 292), tbl([col("Ageing", "tenant"), agg("Ageing", "0-30 days", "sum"), agg("Ageing", "31-60 days", "sum"), agg("Ageing", "61-90 days", "sum"), agg("Ageing", "Over 90 days", "sum")], "Receivables ageing, Dec 2026"))], slicers=False)
    page("Solar ROI", "Measured diesel savings and the next sites worth converting", [
        ((16, 84, 620, 300), visual("lineChart", {"Category": [col("HybridEventStudy", "rel")], "Y": [agg("HybridEventStudy", "litres_invoiced", "avg")]}, "Litres per site-month around conversion (month 0)")),
        ((648, 84, 616, 300), visual("scatterChart", {"Category": [col("HybridCandidates", "site_id")], "X": [agg("HybridCandidates", "saving_ngn_yr", "sum")], "Y": [agg("HybridCandidates", "payback_yrs", "avg")]}, "Payback vs yearly saving, every candidate")),
        ((16, 396, 1248, 292), tbl([col("HybridCandidates", "rank"), col("HybridCandidates", "site_id"), col("HybridCandidates", "state"), col("HybridCandidates", "config"),
                                    agg("HybridCandidates", "litres_saved_yr", "sum"), agg("HybridCandidates", "capex_ngn", "sum"), agg("HybridCandidates", "payback_yrs", "avg"), agg("HybridCandidates", "npv_ngn_8y", "sum")], "Solar candidates ranked by 8-year NPV"))], slicers=False)
    page("Predictive & Risk", "Generator failures, model tests and data-quality checks", [
        ((16, 84, 520, 300), visual("clusteredColumnChart", {"Category": [col("GenfailByPM", "pm_band")], "Y": [agg("GenfailByPM", "failure_rate", "avg")]}, "Next-month failure rate by servicing done")),
        ((548, 84, 716, 300), tbl([col("GenfailWatchlist", "site_id"), col("GenfailWatchlist", "zone"), col("GenfailWatchlist", "config_now"), agg("GenfailWatchlist", "gen_age", "max"),
                                   agg("GenfailWatchlist", "est_hours_since_pm", "max"), agg("GenfailWatchlist", "risk_next_month", "max")], "Send crews here next month")),
        ((16, 396, 410, 292), tbl([col("GenfailModels", "model"), agg("GenfailModels", "roc_auc", "avg"), agg("GenfailModels", "recall_top10", "avg"), agg("GenfailModels", "lift_top10", "avg")], "Generator-failure models (test)")),
        ((438, 396, 410, 292), tbl([col("TheftModels", "method"), agg("TheftModels", "precision", "avg"), agg("TheftModels", "litres_caught_share", "avg")], "Fuel-theft detectors (test)")),
        ((860, 396, 404, 292), tbl([col("DQDetection", "defect"), agg("DQDetection", "injected", "sum"), agg("DQDetection", "detected", "sum"), agg("DQDetection", "recall_pct", "avg")], "Planted data defects found"))], slicers=False)


def main():
    for p in (OUT / f"{NAME}.SemanticModel", OUT / f"{NAME}.Report"):
        if p.exists(): shutil.rmtree(p)
    OUT.mkdir(exist_ok=True)
    fr = frames()
    tables = [table_def(n, df, dts) for n, (df, dts) in fr.items()]
    tables.append(dict(name="DimDate", dataCategory="Time", columns=[
        dict(name="Date", dataType="dateTime", isNameInferred=True, sourceColumn="[Date]", type="calculatedTableColumn", formatString="yyyy-mm-dd"),
        dict(name="Month", dataType="string", isNameInferred=True, sourceColumn="[Month]", type="calculatedTableColumn"),
        dict(name="Year", dataType="string", isNameInferred=True, sourceColumn="[Year]", type="calculatedTableColumn")],
        partitions=[dict(name="DimDate-p", mode="import", source=dict(type="calculated", expression=
            'ADDCOLUMNS ( CALENDAR ( DATE ( 2024, 1, 1 ), DATE ( 2026, 12, 31 ) ), "Month", FORMAT ( [Date], "YYYY-MM" ), "Year", FORMAT ( [Date], "YYYY" ) )'))]))
    tables.append(dict(name="_Measures", columns=[dict(name="Value", dataType="string", isNameInferred=True, sourceColumn="[Value]", type="calculatedTableColumn", isHidden=True)],
                       partitions=[dict(name="Measures-p", mode="import", source=dict(type="calculated", expression='{ "" }'))],
                       measures=[dict(name=n, expression=e, formatString=f) for n, e, f in MEASURES]))
    rels = [dict(name=f"r{i}", fromTable=a, fromColumn=b, toTable=c, toColumn=d) for i, (a, b, c, d) in enumerate(RELS)]
    model = {"compatibilityLevel": 1550, "model": {"culture": "en-US", "defaultPowerBIDataSourceVersion": "powerBI_V3",
             "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True}, "tables": tables, "relationships": rels,
             "annotations": [{"name": "__PBI_TimeIntelligenceEnabled", "value": "0"}]}}
    sm = OUT / f"{NAME}.SemanticModel"; sm.mkdir(parents=True)
    (sm / "definition.pbism").write_text(json.dumps({"version": "1.0", "settings": {}}, indent=2))
    (sm / "model.bim").write_text(json.dumps(model, indent=1, ensure_ascii=False))
    build_pages()
    rp = OUT / f"{NAME}.Report"
    (rp / "StaticResources" / "SharedResources" / "BaseThemes").mkdir(parents=True)
    (rp / "StaticResources" / "RegisteredResources").mkdir(parents=True)
    (rp / "StaticResources" / "SharedResources" / "BaseThemes" / "CY24SU10.json").write_text(json.dumps(dict(THEME, name="CY24SU10"), indent=2))
    (rp / "StaticResources" / "RegisteredResources" / "TowerSight_Theme.json").write_text(json.dumps(THEME, indent=2))
    (OUT / "TowerSight_Theme.json").write_text(json.dumps(THEME, indent=2))
    (rp / "definition.pbir").write_text(json.dumps({"version": "1.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}, "byConnection": None}}, indent=2))
    sections = [{"name": f"ReportSection{i:02d}", "displayName": t, "displayOption": 1, "width": W, "height": H,
                 "config": json.dumps({"objects": {"background": [{"properties": {"color": color(BG), "transparency": lit("0D")}}],
                                                   "outspace": [{"properties": {"color": color(BG)}}]}}),
                 "filters": "[]", "ordinal": i, "visualContainers": v} for i, (t, v) in enumerate(PAGES)]
    cfg = {"version": "5.61", "themeCollection": {"baseTheme": {"name": "CY24SU10", "version": "5.61", "type": 2},
                                                  "customTheme": {"name": "TowerSight_Theme.json", "version": "5.61", "type": 1}},
           "activeSectionIndex": 0, "defaultDrillFilterOtherVisuals": True,
           "settings": {"useNewFilterPaneExperience": True, "allowChangeFilterTypes": True, "useStylableVisualContainerHeader": True, "exportDataMode": 1, "useEnhancedTooltips": True}}
    report = {"config": json.dumps(cfg), "layoutOptimization": 0, "resourcePackages": [
        {"resourcePackage": {"name": "SharedResources", "type": 2, "disabled": False, "items": [{"type": 202, "path": "BaseThemes/CY24SU10.json", "name": "CY24SU10"}]}},
        {"resourcePackage": {"name": "RegisteredResources", "type": 1, "disabled": False, "items": [{"type": 201, "path": "TowerSight_Theme.json", "name": "TowerSight_Theme.json"}]}}],
        "sections": sections}
    (rp / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    (OUT / f"{NAME}.pbip").write_text(json.dumps({"version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}}, indent=2))
    (OUT / "measures.dax").write_text("\n\n".join(f"{n} =\n{e}" for n, e, _ in MEASURES) + "\n")
    (OUT / "OPEN_ME_FIRST.md").write_text(f"""# Open the TowerSight Power BI project

1. Download the repository as a zip and **extract all files** (opening from inside the zip fails).
2. Open Power BI Desktop (2024 or later) and double-click `{NAME}.pbip`.
3. Click **Refresh** on the Home ribbon. The data is embedded in each query, so no file paths or credentials are needed.
4. The state bubble maps need map visuals switched on: File → Options and settings → Options → Security → "Use Map and Filled Map visuals".

The model holds {len(tables)} tables (one row per site-month for 5,000 sites × 36 months), {len(rels)} relationships and {len(MEASURES)} DAX measures (also in `measures.dax`).
Novacrest Towers Nigeria is fictional and the site data is synthetic. Built by {AUTHOR}.
""")
    print("pbip:", len(tables), "tables,", len(rels), "relationships,", len(MEASURES), "measures,", len(sections), "pages,",
          sum(len(v) for _, v in PAGES), "visuals | model.bim", round((sm / "model.bim").stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
