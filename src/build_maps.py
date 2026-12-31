"""Draw Nigeria state choropleths (PNG, transparent) for the deck and the executive summary.

Boundaries: geoBoundaries gbOpen NGA ADM1 (GRID3), CC BY 4.0, simplified in data/geo/nigeria_states.json.
Values come from reports/tables/by_state.csv and genfail_by_state.csv. Run:  python -m src.build_maps
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Polygon

from src import config as C

RAMP = LinearSegmentedColormap.from_list("ts", ["#F9D3E7", "#F39AC9", "#EC4899", "#A855F7", "#4C1D95"])
for f in font_manager.findSystemFonts():
    if "Poppins" in f or "DMSans" in f.replace(" ", ""):
        font_manager.fontManager.addfont(f)
FONT = "Poppins" if any("Poppins" in f.name for f in font_manager.fontManager.ttflist) else "DejaVu Sans"

MAPS = {  # name: (column, label, fmt, reverse = lower is worse)
    "margin": ("margin_ltm", "EBITDA margin 2026", lambda v: f"{v:.0f}%", True),
    "litres": ("litres_per_site_month", "Litres per site per month", lambda v: f"{v:,.0f} L", False),
    "fuel": ("unexpl_value_per_site_ltm", "Unexplained diesel per site, 2026", lambda v: f"₦{v/1e6:.1f}m", False),
    "avail": ("avail_ltm", "Availability 2026", lambda v: f"{v:.2f}%", True),
    "security": ("vandal_per100", "Theft, vandalism & access denial per 100 sites/yr", lambda v: f"{v:.0f}", False),
    "tenancy": ("tenancy_ratio", "Tenants per tower", lambda v: f"{v:.2f}×", False),
    "solar": ("npv_sites", "Sites where solar pays back", lambda v: f"{v:.0f}", False),
    "risk": ("risk_pct", "Mean generator-failure risk", lambda v: f"{v:.1f}%", False),
    "ebitda_tower": ("ebitda_tower_m", "EBITDA per tower per month, 2026", lambda v: f"₦{v/1e6:.1f}m", False),
    "rev_tower": ("rev_tower_m", "Revenue per tower per month, 2026", lambda v: f"₦{v/1e6:.1f}m", False),
}


def load():
    geo = json.loads((C.ROOT / "data/geo/nigeria_states.json").read_text())
    st = pd.read_csv(C.TABLES / "by_state.csv")
    gf = pd.read_csv(C.TABLES / "genfail_by_state.csv")
    st = st.merge(gf[["state", "mean_risk"]], on="state", how="left")
    st["risk_pct"] = 100 * st["mean_risk"]
    st = st.merge(pd.read_csv(C.TABLES / "board_state_league.csv")[["state", "ebitda_tower_m", "rev_tower_m"]], on="state", how="left")
    return geo, st.set_index("state")


def draw(geo, st, key, out, labels=3, w=6.0):
    col, label, fmt, rev = MAPS[key]
    v = st[col]; lo, hi = v.min(), v.max()
    fig, ax = plt.subplots(figsize=(w, w * .82), dpi=300)
    cents = {}
    for name, rings in geo.items():
        val = v.get(name, np.nan)
        t = (val - lo) / (hi - lo) if hi > lo else .5
        col_ = RAMP(1 - t if rev else t)
        for ring in rings:
            ax.add_patch(Polygon(ring, closed=True, facecolor=col_, edgecolor="white", linewidth=.7, joinstyle="round"))
        r = np.array(rings[0]); cents[name] = r.mean(0)
    top = v.sort_values(ascending=rev).head(labels).index
    for name in top:
        x, y = cents[name]
        ax.text(x, y, f"{name} {fmt(v[name])}", ha="center", va="center", fontsize=7, fontfamily=[FONT, "DejaVu Sans"], fontweight="bold", color="white",
                bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.8", fc="#2A0E5E", ec="none", alpha=.9))
    ax.set_xlim(2.6, 14.75); ax.set_ylim(4.2, 13.95); ax.set_aspect(1.0); ax.axis("off")
    plt.subplots_adjust(0, 0, 1, 1)
    fig.savefig(out, transparent=True); plt.close(fig)
    return {"label": label, "lo": fmt(hi if rev else lo), "hi": fmt(lo if rev else hi), "rev": rev}


def main():
    geo, st = load()
    d = C.FIG / "maps"; d.mkdir(parents=True, exist_ok=True)
    meta = {k: draw(geo, st, k, d / f"{k}.png") for k in MAPS}
    (d / "legend.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    print("maps:", ", ".join(meta))


if __name__ == "__main__":
    main()
