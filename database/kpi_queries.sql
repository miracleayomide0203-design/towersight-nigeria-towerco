-- TowerSight KPI queries (SQLite). Each block starts with "-- name:".

-- name: network_availability_by_month
SELECT month, ROUND(AVG(availability_pct), 3) AS availability_pct,
       ROUND(100.0 * SUM(CASE WHEN availability_pct < 99.95 THEN 1 ELSE 0 END) / COUNT(*), 2) AS breach_share_pct
FROM site_month GROUP BY month ORDER BY month;

-- name: chargeable_downtime_recomputed_from_incidents
WITH pw AS (
  SELECT site_id, substr(start_time, 1, 7) AS month, SUM(duration_h) AS h
  FROM incidents WHERE affects_power = 1 AND sla_chargeable = 1 AND duration_h IS NOT NULL
  GROUP BY site_id, month)
SELECT ROUND(SUM(h), 1) AS chargeable_hours FROM pw;

-- name: fuel_unexplained_by_state_last6m
SELECT state, COUNT(*) AS site_months, ROUND(SUM(litres_expected)) AS expected_l, ROUND(SUM(sensor_consumption_l)) AS sensor_l,
       ROUND(100.0 * (SUM(sensor_consumption_l) - SUM(litres_expected)) / SUM(litres_expected), 2) AS unexplained_pct
FROM site_month WHERE sensor_online = 1 AND month >= (SELECT MAX(month) FROM site_month WHERE month <= (SELECT date(MAX(month) || '-01', '-5 months') FROM site_month))
GROUP BY state ORDER BY unexplained_pct DESC;

-- name: vendor_shortfill_ranking
SELECT vendor, COUNT(*) AS tickets, ROUND(SUM(invoiced_litres)) AS invoiced_l,
       ROUND(100.0 * SUM(invoiced_litres - sensor_received_litres) / SUM(invoiced_litres), 2) AS short_pct,
       RANK() OVER (ORDER BY SUM(invoiced_litres - sensor_received_litres) * 1.0 / SUM(invoiced_litres) DESC) AS rank_worst
FROM fuel_deliveries WHERE sensor_received_litres IS NOT NULL GROUP BY vendor;

-- name: sla_penalty_by_tenant_ltm
SELECT tenant, COUNT(*) AS tenancy_months, ROUND(SUM(revenue) / 1e9, 2) AS revenue_bn, ROUND(SUM(sla_penalty) / 1e9, 3) AS penalty_bn,
       ROUND(100.0 * SUM(sla_penalty) / SUM(revenue), 2) AS penalty_pct_of_revenue
FROM tenancy_month WHERE month >= (SELECT date(MAX(month) || '-01', '-11 months') FROM tenancy_month) GROUP BY tenant ORDER BY penalty_bn DESC;

-- name: tenancy_ratio_trend
SELECT month, COUNT(*) AS tenancies, COUNT(DISTINCT site_id) AS sites_with_tenant, ROUND(COUNT(*) * 1.0 / 5000, 3) AS tenancy_ratio
FROM tenancy_month GROUP BY month ORDER BY month;

-- name: worst_sites_ltm_ebitda
SELECT site_id, state, power_config, ROUND(SUM(revenue) / 1e6, 1) AS revenue_m, ROUND(SUM(ebitda) / 1e6, 1) AS ebitda_m,
       ROUND(AVG(availability_pct), 3) AS availability
FROM site_month WHERE month >= (SELECT date(MAX(month) || '-01', '-11 months') FROM site_month)
GROUP BY site_id ORDER BY ebitda_m ASC LIMIT 25;

-- name: integrity_checks
SELECT 'tenancy without site' AS check_name, COUNT(*) AS violations FROM tenancies t LEFT JOIN sites s ON s.site_id = t.site_id WHERE s.site_id IS NULL
UNION ALL SELECT 'incident without site', COUNT(*) FROM incidents i LEFT JOIN sites s ON s.site_id = i.site_id WHERE s.site_id IS NULL
UNION ALL SELECT 'duplicate delivery tickets', COUNT(*) - COUNT(DISTINCT ticket_id) FROM fuel_deliveries
UNION ALL SELECT 'negative invoiced litres', COUNT(*) FROM fuel_deliveries WHERE invoiced_litres < 0
UNION ALL SELECT 'availability outside 0-100', COUNT(*) FROM site_month WHERE availability_pct < 0 OR availability_pct > 100
UNION ALL SELECT 'site-month duplicates', COUNT(*) - COUNT(DISTINCT site_id || month) FROM site_month;
