-- Q3 JSONB: churn rate per contract type (GROUP BY a JSON field, no JOIN)
SELECT doc->'account'->>'contract' AS contract, count(*) AS customers,
       round(avg((doc->>'churn')::boolean::int), 4) AS churn_rate
FROM customer_documents
GROUP BY 1
ORDER BY 1;
