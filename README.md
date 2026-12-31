# TowerSight · Nigeria Towerco Command Centre

**Live dashboard:** https://miracleayomide0203-design.github.io/towersight-nigeria-towerco/

A full analytics build for **Novacrest Towers Nigeria**, a fictional tower company with 5,000 sites across all 36 states and the FCT, serving MTN, Airtel, Globacom, T2 and ISP / 5G tenants from January 2024 to December 2026. It answers the questions a towerco board asks every month: are we making money, where is diesel leaking, where do we miss the SLA, and which fixes pay back first.

Built by **Olumuyiwa Ayomide Olorunfemi**.

> All site-level data is synthetic. Market conditions are anchored to public figures: NBS diesel prices, the CBN exchange rate, off-grid shares, industry diesel use and the 2024 lease structure. See [docs/sources.md](docs/sources.md).

![Command centre](reports/linkedin_pngs/01_command_centre.png)

## Headline results (2026)

| Measure | Value |
|---|---|
| Lease revenue | ₦486bn (+10.1% on 2025) |
| EBITDA margin | 58.8% (2025: 60.8%) |
| Diesel | ₦100bn, 52% of site opex; the diesel index recovers 73% |
| Each ₦100/L on diesel | ≈ ₦1.43bn a year after indexation |
| Power availability | 99.81% vs a 99.95% SLA; 10.7% of site-months breached; ₦9.0bn in credits |
| Unexplained diesel | 3.35m litres, ₦5.8bn |
| Solar hybrid | 420 sites converted, median diesel cut 60%; next 500 sites: ₦21.5bn capex, ₦13.3bn 8-year NPV, 2.2-year median payback |
| Site league | top 20% of towers earn 40% of EBITDA; 28 sites lose money; margin rises from 41% (1 tenant) to 72% (4+) |
| Unit economics & cash | ₦8.1m revenue and ₦4.8m EBITDA per tower per month; DSO 66 days (simulated collections); cash conversion 97.9% |
| Generator-failure model | test ROC-AUC 0.81; top 10% of sites hold 48% of failures |
| Fuel-theft rule | catches 76% of stolen litres at 69% precision (beat Isolation Forest) |

## What's inside

| Folder | Contents |
|---|---|
| `src/` | Data generation (daily simulation), cleaning, analytics, SQL checks, models, maps, deck, PDF and Power BI builders |
| `data/raw`, `data/processed` | Raw synthetic data with planted defects; cleaned tables |
| `data/geo` | Nigeria state boundaries (geoBoundaries / GRID3, CC BY 4.0), simplified |
| `database/kpi_queries.sql` | Named KPI queries and integrity checks (the SQLite file is rebuilt by `python run.py`) |
| `docs/` | The live dashboard (`index.html`, GitHub Pages), [methodology](docs/methodology.md), [sources](docs/sources.md) and [model cards](docs/model_cards) |
| `reports/` | Board deck (`TowerSight_Board_Deck.pptx`), executive summary PDF, 4K page captures, 4:5 PNGs, tables |
| `powerbi/` | Power BI project (`TowerSight.pbip`); see [OPEN_ME_FIRST](powerbi/OPEN_ME_FIRST.md) |
| `tests/` | Integrity, KPI, SLA-band, fee, price-source, model and dashboard tests |

## Dashboard pages

Command centre · Site league · Energy & diesel · Fuel integrity · Uptime & SLA · Outages & security · Tenancy & revenue · Board & cash · Solar ROI · Predictive & risk. Every chart carries data labels; maps of Nigeria's 36 states and the FCT appear where location drives the decision (margin hotspots, security), and other state views are ranked bar charts. Each page has zone and period filters and annotated trends (lease reset, strikes, the May 2026 diesel spike). The dashboard is hand-built HTML and SVG, not Power BI; the Power BI project is a separate deliverable on the same data.

## Run it

```bash
pip install -r requirements.txt
python run.py          # rebuilds data, database, models, dashboard data, maps, deck, PDF and Power BI project, then runs the tests
```

Open `docs/index.html` in a browser to use the dashboard locally.

## Honest notes

- Synthetic data: results show the method, not any real company's performance. Fees, unit costs and SLA bands are illustrative.
- Diesel prices are NBS Diesel Price Watch figures to May 2026. NBS had not published June – December 2026, so those months use market-tracker prices, marked on the chart.
- Collections (payment days by tenant) and sustaining capex are simulated assumptions.
- Models are tested only on months they never saw.

MIT License · © 2026 Olumuyiwa Ayomide Olorunfemi
