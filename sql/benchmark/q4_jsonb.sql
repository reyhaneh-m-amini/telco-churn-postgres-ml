-- Q4 JSONB: the same filter as ONE containment test (@>) that can use the GIN index
SELECT customer_id, (doc->'account'->>'monthly_charges')::numeric AS monthly_charges,
       (doc->>'churn')::boolean AS churn
FROM customer_documents
WHERE doc @> '{"account":  {"contract": "Month-to-month", "payment_method": "Electronic check"},
               "services": {"internet_service": "Fiber optic", "tech_support": false}}'
ORDER BY customer_id;
