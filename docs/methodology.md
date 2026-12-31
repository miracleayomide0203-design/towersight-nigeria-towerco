# Methodology and assumptions

## Portfolio
- 5,000 towers in all 36 states and the FCT, built 2004–2022; monopoles, lattice and guyed towers, and rooftops.
- Tenants: MTN 52%, Airtel 30%, Globacom 12%, T2 4%, ISP / 5G 2% of tenancies; about 1.74 tenants per tower.
- Power set-ups: diesel-only (off-grid), grid + generator, grid + generator + battery, solar hybrid. 45% of sites are off-grid at the start; 420 sites convert to solar hybrid during the window.
- Window: January 2024 to December 2026 (36 months, 1,096 days). "2026" or "last 12 months" means Jan – Dec 2026.

## Daily simulation (src/generate_data.py)
For every site and day: grid hours (state-level supply plus 26 national grid-collapse days), solar output (kWp × 5 peak-sun hours × season × noise), battery cover from surplus, then generator hours for the rest. Diesel burn per run-hour rises with load and generator age. Tanks refuel at 24% (slower in high-risk states); two disruptions are built in (Lagos truckers' strike, Feb 2025; union blockade, Aug 2025).
Theft: about 13% of sites (more in insecure states) have theft spells of 90–420 days that remove 18–42% of delivered litres. Vendors C and F short-fill deliveries. Generator failure risk rises with run-hours since the last service (preventive maintenance compliance varies by site and falls with insecurity) and age; a repair resets wear with probability 0.65.

## Money (src/analytics.py)
- Fees: US$2,400 per tenancy per month before indexation, split 32% USD (US-CPI), 55% NGN (NG-CPI, capped at 20% a year) and 13% diesel-indexed (lagged quarterly average). Illustrative, shaped on the 2024 MTN–IHS renewal.
- Diesel cost = litres invoiced × NBS price × state premium × 0.92 (bulk). Other opex: grid power, maintenance, security, vandalism repairs, rent, levies and insurance (illustrative unit costs, escalated with NG-CPI).
- SLA: 99.95% monthly power availability per tenancy. Credits: 99.5–99.95% → 5%, 99–99.5% → 10%, 98–99% → 20%, below 98% → 30% of that tenancy's monthly fee. Community access denial with notice, state sealing, planned works and tenant fibre cuts are excluded.
- Solar candidates: capex = ₦1.6m per kWp + ₦0.65m per kWh lithium + ₦8m balance of system; saving = litres avoided (measured reduction) × the 2026 average diesel price; NPV over 8 years at 22%.

## Board, site league and cash (src/board.py)
- Site league: every tower's 2026 revenue, opex and EBITDA; best and worst 15 (worst list excludes empty towers, which are shown separately), with a rule-based reason (single tenant, diesel share of revenue, unexplained litres, SLA credits, security cost, generator failures).
- Pareto curve, profit quartiles (1,250 towers each) and margin by number of tenants.
- Unit economics per tower and per tenancy by month; revenue and EBITDA in US$ at the CBN official rate.
- Collections are **simulated**: each tenant pays monthly invoices (net of SLA credits) after an assumed average of MTN 45, Airtel 55, ISP/5G 80, Globacom 120 and T2 150 days (±7%). DSO, ageing and cash conversion follow from that. Real collection terms are confidential and differ.
- Capex: solar conversions at the capex formula below, plus an illustrative sustaining capex of ₦1.2m per tower per year (NG-CPI escalated). Cash after capex = cash collected − site opex − capex, before tax, interest and lease payments.

## Measurement
- Fuel integrity: a Huber (robust) regression of litres on run-hours × load and generator age gives expected litres; anything a tank loses beyond that is unexplained. Flag rule: more than 12% and more than 80 litres above expected in a month.
- Solar effect: difference-in-differences, each converted site against diesel-only sites in the same months.
- Data quality: defects are planted in the raw layer (duplicate tickets, state-name variants, negative litres, implausible durations, sensor-offline months) and cleaning reports what it caught.
- SQL KPIs in database/kpi_queries.sql are recomputed with pandas and compared.

## Limits
Synthetic data shows the method, not any real company's numbers. Unit costs, fees and SLA bands are illustrative. Jun – Dec 2026 diesel prices are market-tracker values because NBS had not published them.
