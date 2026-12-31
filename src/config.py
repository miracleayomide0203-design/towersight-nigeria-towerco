"""Shared settings for TowerSight (Novacrest Towers Nigeria, fictional)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC, DB = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "database" / "towersight.db"
OUT, TABLES, FIG, MODELS, WEB = ROOT / "reports", ROOT / "reports" / "tables", ROOT / "reports" / "figures", ROOT / "models", ROOT / "docs"
for p in (RAW, PROC, TABLES, FIG, MODELS, WEB):
    p.mkdir(parents=True, exist_ok=True)

SEED = 2026
START, END = "2024-01-01", "2026-12-31"          # 36 months, Jan 2024 - Dec 2026
AUTHOR = "Olumuyiwa Ayomide Olorunfemi"
ORG = "Novacrest Towers Nigeria"                  # fictional towerco
PLATFORM = "TowerSight"
N_SITES = 5000
DISCLAIMER = ("Novacrest Towers Nigeria is fictional and every site-level record is synthetic. "
              "Market anchors (diesel prices, FX, fibre-cut rates, off-grid share) come from public sources listed in docs/sources.md.")
LIVE_URL = "https://miracleayomide0203-design.github.io/towersight-nigeria-towerco/"
REPO_URL = "https://github.com/miracleayomide0203-design/towersight-nigeria-towerco"

# Contract and operating assumptions (documented in docs/assumptions.md)
SLA_TARGET = 99.95                     # % monthly power availability per tenancy
SLA_BANDS = [(99.95, 0.00), (99.50, 0.05), (99.00, 0.10), (98.00, 0.20), (0.00, 0.30)]   # availability floor -> credit share of monthly fee
TENANTS = {"MTN": 0.52, "Airtel": 0.30, "Globacom": 0.12, "T2": 0.04, "ISP / 5G": 0.02}
FEE_USD_PER_TENANCY = 2400             # all-in monthly fee, before indexation (illustrative)
FEE_SPLIT = {"usd": 0.32, "ngn": 0.55, "diesel": 0.13}  # MTN-IHS 2024-style: USD (US CPI), NGN (NG CPI, capped), diesel-indexed
SOLAR_CAPEX_NGN_PER_KWP = 1_600_000    # panels, mounting, controller, install
LITHIUM_CAPEX_NGN_PER_KWH = 650_000
DISCOUNT_RATE = 0.22                   # NGN real-ish hurdle rate for capex appraisal
