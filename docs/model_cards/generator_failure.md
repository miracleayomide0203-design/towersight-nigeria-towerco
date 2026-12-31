# Model card: generator failure next month

- **Purpose:** rank sites by the chance their generator fails next month, so field teams visit the riskiest first.
- **Data:** synthetic site-months. Features: generator run-hours (this month and last 3 months), estimated run-hours since the last service, share of due services done, failures in the past 6 months, generator age, load and zone. Nothing from the month being predicted.
- **Split (chronological):** train Jan 2024 - Sep 2025 (+ validation Oct 2025 - Feb 2026); test Mar - Nov 2026.
- **Models:** logistic regression and gradient boosting (scikit-learn).
- **Test results:** gradient boosting ROC-AUC 0.808, PR-AUC 0.163 (base rate 3.4%); the riskiest 10% of site-months hold 48% of failures (4.8× lift). Logistic regression: ROC-AUC 0.803.
- **Use:** a monthly watch-list, not an automatic dispatch rule. Re-train on real maintenance logs before use.
