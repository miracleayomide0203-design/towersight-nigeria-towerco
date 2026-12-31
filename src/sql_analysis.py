"""Load analytical tables into SQLite, run the named KPI queries, and cross-check SQL against pandas.  Run: python -m src.sql_analysis"""
import re
import sqlite3

import pandas as pd

from src import config as C


def main():
    con = sqlite3.connect(C.DB)
    sm = pd.read_csv(C.PROC / "site_month_enriched.csv.gz")
    sm.to_sql("site_month", con, if_exists="replace", index=False)
    pd.read_csv(C.PROC / "tenancy_month.csv.gz").to_sql("tenancy_month", con, if_exists="replace", index=False)
    con.execute("CREATE INDEX IF NOT EXISTS ix_sm ON site_month(site_id, month)")
    sql = (C.ROOT / "database" / "kpi_queries.sql").read_text()
    blocks = re.split(r"^-- name:\s*", sql, flags=re.M)[1:]
    res = {}
    for b in blocks:
        name, q = b.split("\n", 1)
        res[name.strip()] = pd.read_sql(q, con)
        res[name.strip()].to_csv(C.TABLES / f"sql_{name.strip()}.csv", index=False)
    # cross-checks
    sql_h = float(res["chargeable_downtime_recomputed_from_incidents"].chargeable_hours[0])
    pd_h = round(float(sm.down_h_chargeable.sum()), 1)
    sql_av = res["network_availability_by_month"].availability_pct.mean()
    pd_av = sm.groupby("month").availability_pct.mean().mean()
    x = pd.DataFrame([dict(check="Chargeable downtime hours (incidents vs site-month)", sql=sql_h, pandas=pd_h, match=abs(sql_h - pd_h) < 1),
                      dict(check="Mean monthly availability %", sql=round(sql_av, 3), pandas=round(pd_av, 3), match=abs(sql_av - pd_av) < 0.001)])
    x.to_csv(C.TABLES / "sql_vs_pandas_crosscheck.csv", index=False)
    print(x.to_string()); print(res["integrity_checks"].to_string()); print(res["vendor_shortfill_ranking"].to_string()); print(res["sla_penalty_by_tenant_ltm"].to_string())
    con.close()


if __name__ == "__main__":
    main()
