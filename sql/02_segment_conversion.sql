-- Conversion by variant within each device / traffic source / region (for the Tableau dashboard).
WITH seg AS (
    SELECT 'device' AS dimension, device AS segment, variant, COUNT(*) AS sessions, SUM(purchased) AS orders FROM sessions GROUP BY ALL
    UNION ALL
    SELECT 'traffic_source', traffic_source, variant, COUNT(*), SUM(purchased) FROM sessions GROUP BY ALL
    UNION ALL
    SELECT 'region', region, variant, COUNT(*), SUM(purchased) FROM sessions GROUP BY ALL
)
SELECT dimension, segment,
       MAX(CASE WHEN variant = 'control'   THEN sessions END)                    AS control_sessions,
       MAX(CASE WHEN variant = 'treatment' THEN sessions END)                    AS treatment_sessions,
       ROUND(100.0 * MAX(CASE WHEN variant = 'control'   THEN orders * 1.0 / sessions END), 2) AS control_cvr_pct,
       ROUND(100.0 * MAX(CASE WHEN variant = 'treatment' THEN orders * 1.0 / sessions END), 2) AS treatment_cvr_pct
FROM seg
GROUP BY dimension, segment
ORDER BY dimension, segment;
