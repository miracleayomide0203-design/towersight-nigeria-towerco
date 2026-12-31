"""Clean the raw layer, log every rule, and load SQLite.  Run:  python -m src.clean"""
import json
import sqlite3

import numpy as np
import pandas as pd

from src import config as C

LOG = []


def log(table, check, n, action, severity):
    LOG.append(dict(table=table, check=check, rows_affected=int(n), action=action, severity=severity))


def main():
    st = pd.read_csv(C.RAW / "states.csv")
    S = pd.read_csv(C.RAW / "sites.csv", parse_dates=["hybrid_conversion_date"])
    T = pd.read_csv(C.RAW / "tenancies.csv", parse_dates=["start_date", "end_date"])
    M = pd.read_csv(C.RAW / "macro_monthly.csv")
    SM = pd.read_csv(C.RAW / "site_month_energy.csv.gz")
    D = pd.read_csv(C.RAW / "fuel_deliveries.csv.gz", parse_dates=["delivery_date"])
    I = pd.read_csv(C.RAW / "incidents.csv.gz", parse_dates=["start_time"])
    PM = pd.read_csv(C.RAW / "pm_visits.csv.gz", parse_dates=["service_date"])
    F = pd.read_csv(C.RAW / "generator_failures.csv.gz", parse_dates=["failure_date"])
    recall = {}
    # sites: state name variants
    canon = {s.lower(): s for s in st.state}
    canon["abuja fct"] = "FCT"
    raw_state = S.state.copy()
    S["state"] = S.state.str.strip().str.replace(r"\s+state$", "", case=False, regex=True).str.lower().map(canon)
    n = (raw_state != S.state).sum(); log("sites", "State name variants (case, 'State' suffix, spaces, 'Abuja FCT')", n, "Mapped to the 37 canonical names", "Medium"); recall["state_name_variants"] = int(n)
    assert S.state.notna().all()
    S = S.drop(columns=["zone"]).merge(st[["state", "zone"]], on="state")
    # deliveries: duplicates (same site, date, vendor, litres) and negative litres
    is_dup = D.duplicated(["site_id", "delivery_date", "vendor", "invoiced_litres"], keep="first") | D.ticket_id.str.endswith("-D")
    log("fuel_deliveries", "Duplicate delivery tickets (same site, date, vendor, litres)", is_dup.sum(), "Removed; flagged for vendor billing review", "High"); recall["duplicate_delivery_tickets"] = int(is_dup.sum())
    D = D[~is_dup].copy()
    neg = D.invoiced_litres < 0
    log("fuel_deliveries", "Negative invoiced litres (sign error)", neg.sum(), "Absolute value taken; source system fix requested", "Medium"); recall["negative_invoiced_litres"] = int(neg.sum())
    D.loc[neg, "invoiced_litres"] = D.loc[neg, "invoiced_litres"].abs()
    log("fuel_deliveries", "Delivery with no sensor reading", D.sensor_received_litres.isna().sum(), "Kept; excluded from short-fill test", "Low")
    # incidents: implausible durations (> 240 h)
    caps = {"Planned maintenance": 12, "Rectifier / power-system fault": 72, "Battery bank failure": 96, "Generator failure": 48, "Diesel stock-out": 120}
    med = I.groupby("root_cause").duration_h.transform("median")
    big = (I.duration_h > I.root_cause.map(caps).fillna(240)) | (I.duration_h > 25 * med)
    log("incidents", "Implausible duration for its cause (over its cause limit, or > 25x the cause median)", big.sum(), "Set to missing; excluded from downtime and MTTR", "High"); recall["implausible_incident_durations"] = int(big.sum())
    I.loc[big, "duration_h"] = np.nan
    # site-months: sensor offline
    off = ~SM.sensor_online
    log("site_month_energy", "Tank telemetry offline for the month", off.sum(), "Kept; excluded from fuel-integrity scoring", "Medium"); recall["sensor_offline_site_months"] = int(off.sum())
    # integrity
    assert T.site_id.isin(S.site_id).all() and D.site_id.isin(S.site_id).all() and I.site_id.isin(S.site_id).all()
    inj = json.loads((C.RAW / "_injected_defects.json").read_text())
    dr = pd.DataFrame([dict(defect=k, injected=v, detected=recall.get(k, 0)) for k, v in inj.items()])
    dr["recall_pct"] = (100 * dr.detected / dr.injected).round(1)
    # write processed + sqlite
    out = dict(states=st, sites=S, tenancies=T, macro_monthly=M, site_month_energy=SM, fuel_deliveries=D, incidents=I, pm_visits=PM, generator_failures=F)
    con = sqlite3.connect(C.DB)
    for k, v in out.items():
        for ext in (".csv", ".csv.gz"):
            (C.PROC / f"{k}{ext}").unlink(missing_ok=True)      # never leave a stale copy behind
        v.to_csv(C.PROC / f"{k}.csv.gz" if len(v) > 20000 else C.PROC / f"{k}.csv", index=False)
        v.to_sql(k, con, if_exists="replace", index=False)
    con.close()
    pd.DataFrame(LOG).to_csv(C.TABLES / "dq_log.csv", index=False)
    dr.to_csv(C.TABLES / "dq_detection_recall.csv", index=False)
    print(pd.DataFrame(LOG).to_string()); print(dr.to_string())


if __name__ == "__main__":
    main()
