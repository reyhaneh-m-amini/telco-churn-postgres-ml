-- Churn rate per contract type (exploratory analysis for the report)
SELECT ct.name                              AS contract,
       count(*)                             AS customers,
       sum(c.churn::int)                    AS churned,
       round(100.0 * avg(c.churn::int), 1)  AS churn_rate_pct
FROM customers c
JOIN accounts a       ON a.customer_id = c.customer_id
JOIN contract_types ct ON ct.contract_type_id = a.contract_type_id
GROUP BY ct.name
ORDER BY churn_rate_pct DESC;
