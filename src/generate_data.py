"""Generate the synthetic Novacrest Towers Nigeria dataset (5,000 sites, Jan 2024 - Dec 2026).

What is real and what is not:
* Every site, tenancy, delivery and incident is synthetic.
* Scale and behaviour are anchored to public figures: diesel retail prices (NBS Diesel Price Watch),
  NGN/USD (CBN NFEM), 40-50% of tower sites off-grid, ~1,000 litres of diesel per site per month,
  fibre cuts driven mostly by road works, vandalism hot-spot states (ALTON), and the 2024-style lease
  structure (USD/US-CPI, NGN/NG-CPI capped, diesel-indexed component). See docs/sources.md.

The simulation runs day by day for every site: grid supply, solar and battery cover, generator hours,
fuel burn, tank level, refuels (including short-filled deliveries), diesel theft, generator wear and
failures, and incidents. Daily state is aggregated to site-month and event tables.
Run:  python -m src.generate_data
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src import config as C

rng = np.random.default_rng(C.SEED)
DAYS = pd.date_range(C.START, C.END, freq="D")
MONTHS = pd.period_range(C.START, C.END, freq="M")
ND, NS = len(DAYS), C.N_SITES

# ----------------------------------------------------------------------------- states
# name, zone, lat, lon, share of sites, mean grid hours/day (grid-connected sites), security risk, diesel premium, tile col, tile row
STATES = [
    ("Lagos", "South West", 6.52, 3.38, 9.5, 14.0, 1.15, 1.04, 0, 5), ("Ogun", "South West", 7.0, 3.35, 3.8, 11.5, 1.20, 1.00, 0, 4),
    ("Oyo", "South West", 8.0, 3.9, 4.0, 11.0, 0.90, 0.99, 0, 3), ("Osun", "South West", 7.6, 4.5, 2.0, 10.5, 0.85, 0.99, 1, 3),
    ("Ondo", "South West", 7.1, 5.0, 2.0, 10.0, 1.35, 1.00, 1, 4), ("Ekiti", "South West", 7.7, 5.3, 1.3, 9.5, 0.80, 1.00, 2, 3),
    ("Rivers", "South South", 4.85, 6.9, 4.5, 9.5, 1.55, 1.02, 2, 6), ("Delta", "South South", 5.7, 6.0, 3.2, 9.0, 1.60, 1.01, 1, 5),
    ("Edo", "South South", 6.6, 5.9, 2.6, 9.5, 1.40, 1.00, 2, 4), ("Akwa Ibom", "South South", 5.0, 7.85, 2.4, 9.0, 1.45, 1.03, 4, 5),
    ("Cross River", "South South", 5.9, 8.5, 1.6, 8.5, 1.45, 1.02, 5, 4), ("Bayelsa", "South South", 4.8, 6.1, 1.0, 7.5, 1.35, 1.05, 1, 6),
    ("Anambra", "South East", 6.2, 7.0, 3.0, 9.5, 1.00, 1.02, 2, 5), ("Imo", "South East", 5.5, 7.05, 2.6, 9.0, 1.10, 1.02, 3, 6),
    ("Enugu", "South East", 6.5, 7.5, 2.2, 9.5, 0.95, 1.03, 3, 4), ("Abia", "South East", 5.45, 7.5, 1.8, 9.0, 1.00, 1.02, 3, 5),
    ("Ebonyi", "South East", 6.25, 8.1, 1.2, 8.0, 0.90, 1.04, 4, 4),
    ("FCT", "North Central", 9.06, 7.49, 4.5, 15.0, 1.05, 1.00, 2, 2), ("Kogi", "North Central", 7.8, 6.7, 2.0, 8.5, 1.40, 0.98, 3, 3),
    ("Kwara", "North Central", 8.5, 4.55, 1.8, 10.0, 1.00, 0.99, 1, 2), ("Niger", "North Central", 9.9, 5.6, 2.4, 8.5, 1.30, 1.03, 2, 1),
    ("Benue", "North Central", 7.35, 8.75, 2.2, 8.0, 1.15, 0.99, 4, 3), ("Plateau", "North Central", 9.2, 9.5, 2.0, 8.5, 1.10, 1.04, 4, 2),
    ("Nasarawa", "North Central", 8.5, 8.2, 1.5, 9.0, 1.00, 1.05, 3, 2),
    ("Kano", "North West", 12.0, 8.5, 5.5, 9.5, 0.95, 1.02, 4, 0), ("Kaduna", "North West", 10.5, 7.4, 4.0, 9.5, 1.45, 1.02, 3, 1),
    ("Katsina", "North West", 12.99, 7.6, 2.8, 7.5, 1.40, 1.03, 3, 0), ("Sokoto", "North West", 13.05, 5.25, 1.8, 7.0, 1.10, 1.04, 1, 0),
    ("Kebbi", "North West", 11.5, 4.2, 1.5, 7.0, 1.10, 1.03, 1, 1), ("Zamfara", "North West", 12.2, 6.25, 1.4, 6.0, 1.55, 1.04, 2, 0),
    ("Jigawa", "North West", 12.2, 9.35, 1.8, 7.5, 0.90, 1.03, 5, 0),
    ("Bauchi", "North East", 10.3, 9.85, 2.2, 7.0, 1.05, 1.03, 4, 1), ("Borno", "North East", 11.85, 13.15, 2.0, 3.5, 1.60, 1.05, 7, 0),
    ("Yobe", "North East", 12.3, 11.4, 1.2, 4.5, 1.35, 1.05, 6, 0), ("Gombe", "North East", 10.3, 11.2, 1.2, 7.0, 1.00, 1.03, 5, 1),
    ("Adamawa", "North East", 9.3, 12.4, 1.6, 6.5, 1.20, 1.04, 6, 1), ("Taraba", "North East", 8.0, 10.8, 1.4, 6.0, 1.20, 1.04, 5, 2),
]
ST = pd.DataFrame(STATES, columns=["state", "zone", "lat", "lon", "share", "grid_h", "security_risk", "diesel_premium", "tile_col", "tile_row"])
ST["share"] = ST.share / ST.share.sum()

# ----------------------------------------------------------------------------- macro (monthly)
# NBS AGO retail, N/litre. NBS Diesel Price Watch where published (to May 2026); other months to May 2026 interpolated.
# NBS had not published Jun-Dec 2026 at build time: those months use market-tracker diesel prices (see docs/sources.md).
DIESEL_ANCHORS = {"2024-01": 1150, "2024-02": 1257, "2024-05": 1404, "2024-06": 1463, "2024-07": 1379, "2024-11": 1447, "2025-01": 1502,
                  "2025-02": 1501, "2025-04": 1722, "2025-05": 1758, "2025-06": 1814, "2025-07": 1789, "2025-09": 1278, "2025-10": 1399,
                  "2025-11": 1410, "2025-12": 1402, "2026-01": 1362, "2026-02": 1420, "2026-03": 1648, "2026-04": 2475, "2026-05": 3277,
                  "2026-06": 1590, "2026-07": 1500, "2026-08": 1660, "2026-09": 1800, "2026-10": 1820, "2026-11": 1840, "2026-12": 1850}
NBS_PUBLISHED = {"2024-02", "2024-05", "2024-06", "2024-07", "2024-11", "2025-01", "2025-02", "2025-04", "2025-05", "2025-06", "2025-07", "2025-09",
                 "2025-10", "2025-11", "2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05"}
MARKET_EST = {"2026-06", "2026-07", "2026-09", "2026-12"}
FX_ANCHORS = {"2024-01": 1050, "2024-02": 1550, "2024-04": 1300, "2024-06": 1480, "2024-09": 1630, "2024-11": 1690, "2024-12": 1535, "2025-04": 1600,
              "2025-09": 1500, "2025-12": 1450, "2026-01": 1446, "2026-03": 1399, "2026-05": 1375, "2026-06": 1366, "2026-07": 1380, "2026-08": 1365,
              "2026-09": 1329, "2026-10": 1350, "2026-11": 1385, "2026-12": 1397}


def interp(anchors):
    s = pd.Series({pd.Period(k, "M"): v for k, v in anchors.items()}).reindex(MONTHS)
    return s.astype(float).interpolate(limit_direction="both").round(1)


def macro():
    d = interp(DIESEL_ANCHORS); fx = interp(FX_ANCHORS)
    infl = np.array([0.022 if m.year == 2024 else 0.015 if m.year == 2025 else 0.011 for m in MONTHS]); infl[0] = 0.0
    ngcpi = 100 * np.cumprod(1 + infl)
    uscpi = 100 * np.cumprod(np.r_[1, np.full(len(MONTHS) - 1, 0.0025)])
    tariff = np.array([75 if (m.year == 2023 or (m.year == 2024 and m.month < 4)) else 150 if m.year == 2024 else 175 if m.year == 2025 else 190 for m in MONTHS])
    return pd.DataFrame({"month": [str(m) for m in MONTHS], "diesel_ngn_per_litre": d.values, "diesel_source": ["NBS published" if str(m) in NBS_PUBLISHED else ("market tracker" if str(m) in MARKET_EST else "interpolated") for m in MONTHS],
                         "usd_ngn": fx.values, "ng_cpi_index": ngcpi.round(2), "us_cpi_index": uscpi.round(2), "grid_tariff_ngn_per_kwh": tariff})


# ----------------------------------------------------------------------------- sites
def sites():
    st_idx = rng.choice(len(ST), NS, p=ST.share.values)
    S = pd.DataFrame({"site_id": [f"NVC-{i:05d}" for i in range(1, NS + 1)]})
    S["state"] = ST.state.values[st_idx]; S["zone"] = ST.zone.values[st_idx]
    S["lat"] = (ST.lat.values[st_idx] + rng.normal(0, 0.35, NS)).round(4); S["lon"] = (ST.lon.values[st_idx] + rng.normal(0, 0.35, NS)).round(4)
    urban_p = np.where(np.isin(S.state, ["Lagos", "FCT", "Rivers", "Kano", "Oyo"]), 0.68, 0.36)
    S["area"] = np.where(rng.random(NS) < urban_p, "Urban", "Rural")
    S["structure"] = np.where(S.area == "Urban", rng.choice(["Monopole", "Rooftop", "Lattice"], NS, p=[0.48, 0.30, 0.22]), rng.choice(["Lattice", "Monopole", "Guyed"], NS, p=[0.66, 0.28, 0.06]))
    S["height_m"] = np.where(S.structure == "Rooftop", rng.integers(9, 21, NS), rng.integers(30, 66, NS))
    S["build_year"] = rng.integers(2004, 2023, NS)
    # power configuration: 40-50% off-grid in Nigerian towerco portfolios; ~14% hybrid at start, rising to ~20% after conversions
    grid_h = ST.set_index("state").grid_h.reindex(S.state).values
    p_off = np.clip(0.38 + 0.035 * (11 - grid_h) + np.where(S.area == "Rural", 0.10, -0.08), 0.05, 0.9)
    u = rng.random(NS)
    cfg = np.where(u < p_off * 0.74, "DG only (off-grid)", np.where(u < p_off, "Solar hybrid (off-grid)", np.where(rng.random(NS) < 0.12, "Grid + DG + battery", "Grid + DG")))
    S["power_config"] = cfg
    S["gen_kva"] = rng.choice([15, 20, 27, 40], NS, p=[0.30, 0.42, 0.20, 0.08])
    S["gen_install_year"] = np.clip(rng.integers(2014, 2024, NS), S.build_year, None)
    S["battery_type"] = np.where(np.isin(cfg, ["Solar hybrid (off-grid)"]), "Lithium", np.where(cfg == "Grid + DG + battery", rng.choice(["Lithium", "Lead-acid"], NS, p=[0.5, 0.5]), "None"))
    S["battery_kwh"] = np.where(S.battery_type == "Lithium", rng.choice([19.2, 28.8, 38.4], NS), np.where(S.battery_type == "Lead-acid", 14.4, 0.0))
    S["solar_kwp"] = np.where(cfg == "Solar hybrid (off-grid)", rng.choice([8, 10, 12, 14], NS, p=[0.2, 0.35, 0.3, 0.15]), 0)
    S["tank_litres"] = np.where(np.isin(cfg, ["DG only (off-grid)", "Solar hybrid (off-grid)"]), rng.choice([1500, 2000, 2500], NS, p=[0.3, 0.5, 0.2]), rng.choice([1000, 1500], NS, p=[0.6, 0.4]))
    tile = ST.set_index("state")[["tile_col", "tile_row"]]
    return S, grid_h


# ----------------------------------------------------------------------------- tenancies
def tenancies(S):
    n_ten = rng.choice([1, 2, 3, 4], NS, p=[0.44, 0.38, 0.15, 0.03])
    names = list(C.TENANTS); pw = np.array(list(C.TENANTS.values()))
    rows = []
    for i, k in enumerate(n_ten):
        chosen = list(rng.choice(names[:4], size=min(k, 4), replace=False, p=pw[:4] / pw[:4].sum()))
        for j, t in enumerate(chosen):
            start = pd.Timestamp(rng.integers(2006, 2023), rng.integers(1, 13), 1)
            rows.append((S.site_id[i], t, "Anchor" if j == 0 else "Colocation", max(start, pd.Timestamp(S.build_year[i], 1, 1)), pd.NaT))
    T = pd.DataFrame(rows, columns=["site_id", "tenant", "tenancy_type", "start_date", "end_date"])
    # new colocations during the period (~1.6%/yr of sites) incl. ISP/5G small cells
    new_sites = rng.choice(S.site_id[n_ten < 4], 260, replace=False)
    nd = pd.to_datetime(rng.choice(pd.date_range("2024-01-01", C.END, freq="MS"), 260))
    nt = rng.choice(names, 260, p=[0.30, 0.30, 0.10, 0.05, 0.25])
    T = pd.concat([T, pd.DataFrame({"site_id": new_sites, "tenant": nt, "tenancy_type": "Colocation", "start_date": nd, "end_date": pd.NaT})], ignore_index=True)
    T = T.drop_duplicates(["site_id", "tenant"], keep="first")
    # churn: one tenant relocates a batch of tenancies to a rival towerco in mid-2025; small scattered decommissions
    mtn = T[(T.tenant == "MTN") & (T.tenancy_type == "Colocation") & (T.start_date < "2024-01-01")].index
    reloc = rng.choice(mtn, min(150, len(mtn)), replace=False)
    T.loc[reloc, "end_date"] = pd.to_datetime(rng.choice(pd.date_range("2025-06-01", "2025-09-01", freq="MS"), len(reloc)))
    T.loc[reloc, "end_reason"] = "Relocated to competing towerco"
    other = rng.choice(T.index.difference(reloc), 90, replace=False)
    T.loc[other, "end_date"] = pd.to_datetime(rng.choice(pd.date_range("2024-03-01", C.END, freq="MS"), 90))
    T.loc[other, "end_reason"] = "Decommissioned / network rationalisation"
    T["tenancy_id"] = [f"TNC-{i:06d}" for i in range(1, len(T) + 1)]
    T["sla_target_pct"] = C.SLA_TARGET
    T["fee_usd_base"] = (C.FEE_USD_PER_TENANCY * np.where(T.tenancy_type == "Anchor", 1.0, 0.88) * rng.normal(1, 0.06, len(T))).round(0)
    return T[["tenancy_id", "site_id", "tenant", "tenancy_type", "start_date", "end_date", "end_reason", "sla_target_pct", "fee_usd_base"]]


# ----------------------------------------------------------------------------- daily simulation
def simulate(S, grid_h_state, T, M):
    st = ST.set_index("state")
    sec = st.security_risk.reindex(S.state).values; dprem = st.diesel_premium.reindex(S.state).values
    cfg = S.power_config.values
    has_grid = np.isin(cfg, ["Grid + DG", "Grid + DG + battery"])
    hybrid = cfg == "Solar hybrid (off-grid)"
    # conversions: 330 DG-only sites converted to solar hybrid during the period (programme), staggered
    conv_pool = np.where(cfg == "DG only (off-grid)")[0]
    conv = rng.choice(conv_pool, 420, replace=False)
    conv_day = rng.integers(120, ND - 150, len(conv))
    conv_date = np.full(NS, -1); conv_date[conv] = conv_day
    solar_kwp = S.solar_kwp.values.astype(float).copy(); solar_kwp[conv] = rng.choice([10, 12, 14], len(conv))
    batt_kwh = S.battery_kwh.values.astype(float).copy(); batt_kwh[conv] = rng.choice([28.8, 38.4], len(conv))
    # tenants per site per day -> load
    td = np.zeros((NS, ND), dtype=np.int8)
    sidx = pd.Series(np.arange(NS), index=S.site_id)
    for r in T.itertuples():
        a = max(0, (r.start_date - DAYS[0]).days); b = ND if pd.isna(r.end_date) else max(0, (r.end_date - DAYS[0]).days)
        td[sidx[r.site_id], a:b] += 1
    td = np.maximum(td, 1)
    load_kw = (0.9 + 1.35 * td + rng.normal(0, 0.15, (NS, 1))).astype(np.float32)
    age0 = (2024 - S.gen_install_year.values).astype(float)
    rate_base = (0.85 + 0.30 * load_kw) * (1 + 0.012 * age0[:, None])   # litres per DG hour
    # month index per day, seasons
    mi = np.array([(d.year - DAYS[0].year) * 12 + d.month - DAYS[0].month for d in DAYS])
    mon = np.array([d.month for d in DAYS])
    solar_season = np.select([np.isin(mon, [6, 7, 8, 9]), np.isin(mon, [12, 1, 2])], [0.72, 0.86], 1.0)
    grid_season = np.select([np.isin(mon, [3, 4]), np.isin(mon, [7, 8, 9])], [0.85, 1.08], 1.0)
    # national grid collapse days (several per year)
    collapse = np.zeros(ND, bool); collapse[rng.choice(ND, 26, replace=False)] = True
    # diesel supply disruptions: Lagos/Ogun truckers (Feb 2025), union blockade (Aug 2025)
    disrupt = np.zeros((NS, ND), bool)
    lag = np.isin(S.state, ["Lagos", "Ogun"]); d1 = (DAYS >= "2025-02-20") & (DAYS <= "2025-02-27"); disrupt[np.ix_(lag, d1)] = True
    d2 = (DAYS >= "2025-08-05") & (DAYS <= "2025-08-11"); disrupt[np.ix_(rng.random(NS) < 0.35, d2)] = True
    # theft regimes: ~9% of sites have one or more theft spells
    theft_frac = np.zeros((NS, ND), np.float32)
    thief = rng.random(NS) < 0.13 * np.clip(sec, 0.8, 1.6) / 1.15
    for i in np.where(thief)[0]:
        for _ in range(rng.integers(1, 3)):
            a = rng.integers(0, ND - 60); L = rng.integers(90, 420)
            theft_frac[i, a:a + L] = rng.uniform(0.18, 0.42)
    # vendors: 8 diesel vendors, two of which short-fill at some sites
    vendor_names = ["Vendor A", "Vendor B", "Vendor C", "Vendor D", "Vendor E", "Vendor F", "Vendor G", "Vendor H"]
    zone_vendor = {z: rng.choice(8, 3, replace=False) for z in ST.zone.unique()}
    site_vendor = np.array([rng.choice(zone_vendor[z]) for z in S.zone])
    shortfill_rate = np.array([0, 0, 0.06, 0, 0, 0.09, 0, 0])[site_vendor] * (rng.random(NS) < 0.6)
    # state
    tank_cap = S.tank_litres.values.astype(float)
    tank = tank_cap * rng.uniform(0.4, 0.9, NS)
    hours_since_pm = rng.uniform(0, 250, NS)
    pm_compliance = np.clip(rng.beta(6, 2, NS) - 0.12 * (sec - 1), 0.25, 0.98)   # O&M contractor discipline varies by site
    dg_down_until = np.full(NS, -1)
    out = {k: np.zeros((NS, ND), np.float32) for k in ["grid_h", "solar_h", "batt_h", "dg_h", "burn", "theft", "down_fuel", "down_dg", "tank"]}
    deliveries, pm_visits, dg_fail = [], [], []
    pending = np.full(NS, -1)   # day a requested refuel arrives
    for d in range(ND):
        # supply sources
        g = np.where(has_grid, np.clip(rng.normal(grid_h_state * grid_season[d], 3.2), 0, 24), 0.0)
        if collapse[d]:
            g = g * rng.uniform(0, 0.25, NS)
        is_hyb = hybrid | ((conv_date >= 0) & (d >= conv_date))
        # solar: daily energy = kWp x ~5 peak-sun-hours x season x weather; covers daytime load, surplus charges the battery
        e_sol = np.where(is_hyb, solar_kwp * 5.0 * solar_season[d] * np.clip(rng.normal(1, 0.18, NS), 0.3, 1.3), 0.0)
        sol = np.minimum(10.0, e_sol / load_kw[:, d])
        surplus_kwh = np.maximum(0, e_sol - sol * load_kw[:, d])
        batt_cap_h = batt_kwh * 0.8 / load_kw[:, d]
        bat = np.where(batt_kwh > 0, np.minimum(batt_cap_h, np.where(is_hyb, surplus_kwh * 0.9 / load_kw[:, d], 3.0)), 0.0)
        need = np.clip(24 - g - sol - bat, 0, 24)
        # generator availability (failure hazard rises with hours since PM)
        hazard = 0.000013 * np.minimum(need, 24) * np.minimum(1 + (hours_since_pm / 250) ** 3, 40) * (1 + 0.06 * age0)   # per run-hour wear; overdue service bites hard
        fails = (rng.random(NS) < hazard) & (dg_down_until < d)
        for i in np.where(fails)[0]:
            rep = int(rng.random() < 0.15); dg_down_until[i] = d + rep
            dg_fail.append((i, d, round(float(hours_since_pm[i]), 1)))
            if rng.random() < 0.65:          # most repair call-outs also service the set
                hours_since_pm[i] = 0
        dg_ok = dg_down_until < d
        # fuel
        rate = rate_base[:, d] * (1 + 0.06 * (hours_since_pm > 300))
        possible_h = np.where(rate > 0, tank / rate, 0)
        run_h = np.where(dg_ok, np.minimum(need, possible_h), 0)
        down_fuel = np.where(dg_ok, np.maximum(0, need - possible_h), 0)
        down_dg = np.where(~dg_ok, need, 0) * np.where(fails, rng.uniform(0.08, 0.35, NS), 1.0)
        burn = run_h * rate * rng.normal(1.0, 0.04, NS)
        theft = np.minimum(np.maximum(tank - burn, 0), burn * theft_frac[:, d] + (theft_frac[:, d] > 0) * rng.exponential(8, NS))
        tank = np.maximum(0, tank - burn - theft)
        hours_since_pm += run_h
        # PM visits
        due = hours_since_pm >= 250
        do_pm = due & (rng.random(NS) < 0.5 * pm_compliance ** 4)   # weak contractors leave services overdue for weeks
        for i in np.where(do_pm)[0]:
            pm_visits.append((i, d, round(float(hours_since_pm[i]), 1)))
        hours_since_pm[do_pm] = 0
        # refuel: request at 30% tank, delivered 1-4 days later unless disrupted
        req = (tank < 0.24 * tank_cap) & (pending < 0)
        lag_days = rng.integers(1, 3, NS) + (rng.random(NS) < 0.30 * sec) * rng.integers(1, 5, NS)
        pending[req] = d + lag_days[req]
        arrive = (pending == d) & ~disrupt[:, d]
        pending[(pending == d) & disrupt[:, d]] = d + 1
        for i in np.where(arrive)[0]:
            inv = round(float(tank_cap[i] - tank[i]) / 10) * 10
            if inv < 100:
                pending[i] = -1; continue
            sf = shortfill_rate[i] * rng.uniform(0.5, 1.5) if shortfill_rate[i] > 0 and rng.random() < 0.7 else 0.0
            deliv = inv * (1 - sf)
            tank[i] = min(tank_cap[i], tank[i] + deliv)
            deliveries.append((i, d, inv, round(deliv, 1), int(site_vendor[i])))
            pending[i] = -1
        for k, v in (("grid_h", g), ("solar_h", sol), ("batt_h", bat), ("dg_h", run_h), ("burn", burn), ("theft", theft), ("down_fuel", down_fuel), ("down_dg", down_dg), ("tank", tank)):
            out[k][:, d] = v
    meta = dict(conv=conv, conv_day=conv_day, thief=thief, site_vendor=site_vendor, shortfill_rate=shortfill_rate, vendor_names=vendor_names,
                load_kw=load_kw, td=td, sec=sec, dprem=dprem, mi=mi, pm_compliance=pm_compliance)
    return out, deliveries, pm_visits, dg_fail, meta


# ----------------------------------------------------------------------------- incidents (non-fuel causes)
CAUSES = {  # cause: (base rate per site-day, mean hours, sd log, chargeable share, scales with security)
    "Equipment theft / vandalism": (0.00055, 14, 0.8, 1.0, True),
    "Access denial (community / landlord)": (0.00045, 20, 0.9, 0.35, True),
    "State agency site sealing (levies)": (0.00005, 52, 0.6, 0.0, False),
    "Rectifier / power-system fault": (0.0007, 4.5, 0.6, 1.0, False),
    "Battery bank failure": (0.0004, 6, 0.6, 1.0, False),
    "Fibre cut (tenant transmission)": (0.0026, 9, 0.7, 0.0, False),
    "Planned maintenance": (0.0009, 1.5, 0.4, 0.0, False),
}


def incidents(S, sim, meta, dg_fail):
    rows = []
    sec = meta["sec"]; lagos_road = np.where(np.isin(S.state, ["Lagos", "FCT", "Rivers", "Ogun", "Kano"]), 1.5, 1.0)
    for cause, (rate, mh, sdl, charge, by_sec) in CAUSES.items():
        mult = (sec ** 2 if by_sec else 1.0) * (lagos_road if cause.startswith("Fibre") else 1.0)
        trend = np.linspace(0.85, 1.25, ND) if (by_sec or cause.startswith("Fibre")) else np.ones(ND)
        lam = np.outer(rate * mult, trend)
        hit = rng.random((NS, ND)) < lam
        si, di = np.where(hit)
        for i, d in zip(si, di):
            hrs = float(np.clip(rng.lognormal(np.log(mh), sdl), 0.3, 240))
            rows.append((i, d, cause, hrs, rng.random() < charge))
    # power outages from the daily simulation (fuel stock-out, DG failure without cover)
    for key, cause in (("down_fuel", "Diesel stock-out"), ("down_dg", "Generator failure")):
        si, di = np.where(sim[key] > 0.05)
        for i, d in zip(si, di):
            rows.append((i, d, cause, float(sim[key][i, d]), True))
    I = pd.DataFrame(rows, columns=["si", "di", "root_cause", "duration_h", "sla_chargeable"])
    I["site_id"] = S.site_id.values[I.si]
    I["start_time"] = DAYS[I.di] + pd.to_timedelta(rng.integers(0, 24 * 60, len(I)), unit="m")
    I["duration_h"] = I.duration_h.round(2)
    I["affects_power"] = ~I.root_cause.isin(["Fibre cut (tenant transmission)"])
    I["exclusion_reason"] = np.where(I.sla_chargeable, "", np.where(I.root_cause.str.startswith("Planned"), "Planned (notified)",
                                     np.where(I.root_cause.str.startswith("Fibre"), "Tenant scope (transmission)", "Force majeure / third party")))
    I = I.sort_values("start_time").reset_index(drop=True)
    I["incident_id"] = [f"INC-{i:07d}" for i in range(1, len(I) + 1)]
    return I[["incident_id", "site_id", "start_time", "root_cause", "duration_h", "affects_power", "sla_chargeable", "exclusion_reason", "di"]]


def main():
    M = macro()
    S, grid_h_state = sites()
    T = tenancies(S)
    sim, deliv, pmv, dgf, meta = simulate(S, grid_h_state, T, M)
    I = incidents(S, sim, meta, dgf)
    mi = meta["mi"]
    # ---- site-month energy & fuel
    def agg(a):
        out = np.zeros((NS, len(MONTHS)), np.float64)
        for m in range(len(MONTHS)):
            out[:, m] = a[:, mi == m].sum(1)
        return out
    G, SO, BA, DG, BU, TH = (agg(sim[k]) for k in ("grid_h", "solar_h", "batt_h", "dg_h", "burn", "theft"))
    rate_ref = agg(sim["dg_h"] * 0 + 1)  # days in month per site
    D = pd.DataFrame(deliv, columns=["si", "di", "invoiced_litres", "delivered_litres", "vendor"])
    D["month_i"] = mi[D.di]
    inv_m = D.pivot_table(index="si", columns="month_i", values="invoiced_litres", aggfunc="sum").reindex(index=range(NS), columns=range(len(MONTHS))).fillna(0).values
    del_m = D.pivot_table(index="si", columns="month_i", values="delivered_litres", aggfunc="sum").reindex(index=range(NS), columns=range(len(MONTHS))).fillna(0).values
    tank_start = np.stack([sim["tank"][:, mi == m][:, 0] for m in range(len(MONTHS))], 1)
    tank_end = np.stack([sim["tank"][:, mi == m][:, -1] for m in range(len(MONTHS))], 1)
    sm = []
    ld = meta["load_kw"]
    for m, per in enumerate(MONTHS):
        days = rate_ref[:, m]
        sm.append(pd.DataFrame({"site_id": S.site_id, "month": str(per), "days": days.astype(int), "grid_hours": G[:, m].round(1), "solar_hours": SO[:, m].round(1),
                                "battery_hours": BA[:, m].round(1), "dg_run_hours": DG[:, m].round(1), "avg_load_kw": ld[:, mi == m].mean(1).round(2),
                                "tenants_active": meta["td"][:, mi == m].max(1), "litres_invoiced": inv_m[:, m].round(0), "litres_delivered_true": del_m[:, m].round(0),
                                "sensor_tank_start_l": tank_start[:, m].round(0), "sensor_tank_end_l": tank_end[:, m].round(0),
                                "litres_burned_true": BU[:, m].round(1), "litres_stolen_true": TH[:, m].round(1)}))
    SM = pd.concat(sm, ignore_index=True)
    # sensor-measured consumption = tank drop + delivered (sensor sees the true delivered volume)
    SM["sensor_consumption_l"] = (SM.sensor_tank_start_l + SM.litres_delivered_true - SM.sensor_tank_end_l).clip(lower=0).round(0)
    # sensor outages: 0.8% of site-months have no tank telemetry
    off = rng.random(len(SM)) < 0.008
    SM.loc[off, ["sensor_consumption_l", "sensor_tank_start_l", "sensor_tank_end_l"]] = np.nan
    SM["sensor_online"] = ~off
    # ---- tables to write
    st = ST[["state", "zone", "lat", "lon", "grid_h", "security_risk", "diesel_premium", "tile_col", "tile_row"]].rename(columns={"grid_h": "avg_grid_hours_per_day"})
    conv_dates = pd.Series(pd.NaT, index=S.index, dtype="datetime64[ns]")
    conv_dates.iloc[meta["conv"]] = DAYS[meta["conv_day"]]
    S["hybrid_conversion_date"] = conv_dates.values
    S["diesel_vendor"] = np.array(meta["vendor_names"])[meta["site_vendor"]]
    D["site_id"] = S.site_id.values[D.si]; D["delivery_date"] = DAYS[D.di]; D["vendor"] = np.array(meta["vendor_names"])[D.vendor]
    D = D.sort_values("delivery_date").reset_index(drop=True); D["ticket_id"] = [f"DLV-{i:07d}" for i in range(1, len(D) + 1)]
    Dw = D[["ticket_id", "site_id", "delivery_date", "vendor", "invoiced_litres"]].copy()
    Dw["sensor_received_litres"] = (D.delivered_litres * rng.normal(1.0, 0.006, len(D))).round(0)   # +/-0.6% sensor reading error
    sensor_off_ticket = rng.random(len(Dw)) < 0.01
    Dw.loc[sensor_off_ticket, "sensor_received_litres"] = np.nan
    PM = pd.DataFrame(pmv, columns=["si", "di", "run_hours_at_service"]); PM["site_id"] = S.site_id.values[PM.si]; PM["service_date"] = DAYS[PM.di]
    PM["visit_id"] = [f"PM-{i:07d}" for i in range(1, len(PM) + 1)]
    F = pd.DataFrame(dgf, columns=["si", "di", "run_hours_since_pm"]); F["site_id"] = S.site_id.values[F.si]; F["failure_date"] = DAYS[F.di]
    # ---- injected data-quality defects (raw layer only)
    defects = {}
    dup = Dw.sample(320, random_state=1).copy(); dup["ticket_id"] = dup.ticket_id + "-D"; Dw = pd.concat([Dw, dup], ignore_index=True); defects["duplicate_delivery_tickets"] = 320
    bad = rng.choice(len(S), 180, replace=False); S.loc[bad, "state"] = S.loc[bad, "state"].map(lambda s: rng.choice([s.upper(), s + " State", " " + s.lower()]) if s != "FCT" else "Abuja FCT"); defects["state_name_variants"] = 180
    neg = rng.choice(len(Dw), 60, replace=False); Dw.loc[neg, "invoiced_litres"] = -Dw.loc[neg, "invoiced_litres"]; defects["negative_invoiced_litres"] = 60
    big = rng.choice(len(I), 40, replace=False); I.loc[big, "duration_h"] = I.loc[big, "duration_h"] * 100; defects["implausible_incident_durations"] = 40
    defects["sensor_offline_site_months"] = int(off.sum())
    # ---- write
    st.to_csv(C.RAW / "states.csv", index=False)
    S.to_csv(C.RAW / "sites.csv", index=False)
    T.to_csv(C.RAW / "tenancies.csv", index=False)
    M.to_csv(C.RAW / "macro_monthly.csv", index=False)
    SM.drop(columns=["litres_burned_true", "litres_stolen_true", "litres_delivered_true"]).to_csv(C.RAW / "site_month_energy.csv.gz", index=False)
    Dw.to_csv(C.RAW / "fuel_deliveries.csv.gz", index=False)
    I.drop(columns=["di"]).to_csv(C.RAW / "incidents.csv.gz", index=False)
    PM[["visit_id", "site_id", "service_date", "run_hours_at_service"]].to_csv(C.RAW / "pm_visits.csv.gz", index=False)
    F[["site_id", "failure_date", "run_hours_since_pm"]].to_csv(C.RAW / "generator_failures.csv.gz", index=False)
    # daily traces for six example sites (3 with theft spells, 3 clean) for the fuel-integrity drill-down
    ex = list(rng.choice(np.where(meta["thief"])[0], 3, replace=False)) + list(rng.choice(np.where(~meta["thief"] & ~np.isin(S.power_config, ["Grid + DG"]))[0], 3, replace=False))
    tr = pd.concat([pd.DataFrame({"site_id": S.site_id[i], "date": DAYS, "dg_run_hours": sim["dg_h"][i].round(2), "tank_litres": sim["tank"][i].round(0)}) for i in ex])
    tr.to_csv(C.RAW / "example_site_daily.csv", index=False)
    # ground truth for model evaluation only (never used as a feature)
    gt = SM[["site_id", "month", "litres_burned_true", "litres_stolen_true", "litres_delivered_true"]]
    gt.to_csv(C.MODELS / "ground_truth_fuel.csv.gz", index=False)
    (C.RAW / "_injected_defects.json").write_text(json.dumps(defects, indent=2))
    (C.MODELS / "ground_truth_meta.json").write_text(json.dumps({"theft_sites": S.site_id[meta["thief"]].tolist(), "shortfill_vendors": ["Vendor C", "Vendor F"],
                                                                 "converted_sites": S.site_id.values[meta["conv"]].tolist(), "example_sites": S.site_id.values[ex].tolist()}))
    print("sites", len(S), "tenancies", len(T), "site-months", len(SM), "deliveries", len(Dw), "incidents", len(I), "pm visits", len(PM), "dg failures", len(F))
    print("litres/site/month (true burn+theft)", round((SM.litres_burned_true + SM.litres_stolen_true).mean(), 0), "| theft share", round(SM.litres_stolen_true.sum() / (SM.litres_burned_true + SM.litres_stolen_true).sum() * 100, 2), "%")
    print("off-grid share", round(np.isin(S.power_config, ["DG only (off-grid)", "Solar hybrid (off-grid)"]).mean() * 100, 1), "% | hybrid at end", round((np.isin(S.power_config, ["Solar hybrid (off-grid)"]).sum() + len(meta["conv"])) / NS * 100, 1), "%")


if __name__ == "__main__":
    main()
