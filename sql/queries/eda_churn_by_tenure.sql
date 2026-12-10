-- Churn rate per tenure bucket (years with the company)
SELECT CASE WHEN a.tenure_months < 12 THEN '0-1 yr'
            WHEN a.tenure_months < 24 THEN '1-2 yrs'
            WHEN a.tenure_months < 48 THEN '2-4 yrs'
            ELSE '4+ yrs' END               AS tenure_bucket,
       count(*)                             AS customers,
       round(100.0 * avg(c.churn::int), 1)  AS churn_rate_pct
FROM customers c
JOIN accounts a ON a.customer_id = c.customer_id
GROUP BY 1
ORDER BY min(a.tenure_months);
