-- Q3 relational: churn rate per contract type (JOIN + GROUP BY over all rows)
SELECT ct.name AS contract, count(*) AS customers, round(avg(c.churn::int), 4) AS churn_rate
FROM customers c
JOIN accounts       a  ON a.customer_id       = c.customer_id
JOIN contract_types ct ON ct.contract_type_id = a.contract_type_id
GROUP BY ct.name
ORDER BY ct.name;
