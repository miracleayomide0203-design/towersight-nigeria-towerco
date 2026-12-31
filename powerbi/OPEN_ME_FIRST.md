# Open the TowerSight Power BI project

1. Download the repository as a zip and **extract all files** (opening from inside the zip fails).
2. Open Power BI Desktop (2024 or later) and double-click `TowerSight.pbip`.
3. Click **Refresh** on the Home ribbon. The data is embedded in each query, so no file paths or credentials are needed.
4. The state bubble maps need map visuals switched on: File → Options and settings → Options → Security → "Use Map and Filled Map visuals".

The model holds 24 tables (one row per site-month for 5,000 sites × 36 months), 7 relationships and 24 DAX measures (also in `measures.dax`).
Novacrest Towers Nigeria is fictional and the site data is synthetic. Built by Olumuyiwa Ayomide Olorunfemi.
