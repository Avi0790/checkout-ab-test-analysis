-- Payment-page latency vs completion, by device and latency band.
WITH banded AS (
    SELECT device,
           CASE WHEN payment_page_latency_ms < 1000 THEN '1: <1s'
                WHEN payment_page_latency_ms < 2000 THEN '2: 1-2s'
                WHEN payment_page_latency_ms < 3000 THEN '3: 2-3s'
                ELSE '4: 3s+' END AS latency_band,
           payment_page_latency_ms, submitted_payment, purchased
    FROM sessions
    WHERE started_checkout = 1
)
SELECT device, latency_band,
       COUNT(*)                                                       AS checkouts,
       ROUND(MEDIAN(payment_page_latency_ms), 0)                      AS median_latency_ms,
       ROUND(100.0 * SUM(purchased) / NULLIF(SUM(submitted_payment), 0), 2) AS payment_to_purchase_pct,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY device), 1) AS share_of_device_checkouts_pct
FROM banded
GROUP BY device, latency_band
ORDER BY device, latency_band;
