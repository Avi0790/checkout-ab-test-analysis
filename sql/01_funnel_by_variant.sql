-- Step-by-step funnel by variant, with step-to-step conversion (LAG window).
WITH steps AS (
    SELECT variant, 1 AS step_order, 'session'          AS step, COUNT(*)               AS users FROM sessions GROUP BY variant
    UNION ALL SELECT variant, 2, 'added_to_cart',     SUM(added_to_cart)     FROM sessions GROUP BY variant
    UNION ALL SELECT variant, 3, 'started_checkout',  SUM(started_checkout)  FROM sessions GROUP BY variant
    UNION ALL SELECT variant, 4, 'submitted_payment', SUM(submitted_payment) FROM sessions GROUP BY variant
    UNION ALL SELECT variant, 5, 'purchased',         SUM(purchased)         FROM sessions GROUP BY variant
)
SELECT variant, step_order, step, users,
       ROUND(100.0 * users / FIRST_VALUE(users) OVER w, 2)                      AS pct_of_sessions,
       ROUND(100.0 * users / LAG(users) OVER w, 2)                              AS step_conversion_pct
FROM steps
WINDOW w AS (PARTITION BY variant ORDER BY step_order)
ORDER BY variant, step_order;
