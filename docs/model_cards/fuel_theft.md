# Model card: fuel-theft detection

- **Purpose:** find site-months where diesel disappears beyond what the generator burned.
- **Ground truth:** the simulation's hidden theft record (models/ground_truth_fuel.csv.gz), used only for scoring.
- **Test:** 2026-01 to 2026-12, 59,262 site-months, 7,658 with theft.

| Method | Flagged | Precision | Stolen litres caught | ROC-AUC |
|---|---|---|---|---|
| Engineering rule: >12% and >80 L unexplained (recommended) | 4,432 | 69% | 76% | n/a |
| Isolation Forest, top 5% of site-months | 2,963 | 60% | 35% | 0.954 |
| Litres-ranked score, top 5% of site-months | 2,963 | 54% | 46% | 0.932 |

- **Decision:** the engineering rule catches the most stolen litres and is easy to explain to field teams, so it is the recommendation. Isolation Forest ranks well (high ROC-AUC) but at a 5% review budget it misses most stolen litres.
- **Limits:** sensor drift and meter faults look like theft; every flag needs a site audit.
