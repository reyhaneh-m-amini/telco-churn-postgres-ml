-- Churn rate per internet service type
SELECT s.internet_service,
       count(*)                             AS customers,
       round(100.0 * avg(c.churn::int), 1)  AS churn_rate_pct,
       round(avg(a.monthly_charges), 2)     AS avg_monthly_charges
FROM customers c
JOIN services s ON s.customer_id = c.customer_id
JOIN accounts a ON a.customer_id = c.customer_id
GROUP BY s.internet_service
ORDER BY churn_rate_pct DESC;
