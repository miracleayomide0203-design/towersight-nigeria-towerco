# Model card: zone diesel-demand forecast

- **Purpose:** forecast next month's litres by zone for fuel procurement and truck planning.
- **Model:** gradient boosting on lags (1, 2 and 12 months), month of year, a trend term and zone, against two naive baselines.
- **Test:** Jul - Dec 2026 (6 months x 6 zones).

| Method | MAE | MAPE | Bias |
|---|---|---|---|
| Gradient boosting (lags + month) | 22,919 L | 2.91% | -0.7% |
| Last month (naive) | 33,696 L | 4.40% | +0.1% |
| Same month last year | 24,083 L | 3.09% | +1.7% |

- **Limits:** a strike or blockade month is not predictable from lags; planners should overlay known events.
