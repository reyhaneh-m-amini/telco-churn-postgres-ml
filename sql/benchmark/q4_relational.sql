-- Q4 relational: selective multi-condition filter
-- (fiber-optic, month-to-month, electronic-check customers WITHOUT tech support)
SELECT c.customer_id, a.monthly_charges, c.churn
FROM customers c
JOIN accounts        a  ON a.customer_id        = c.customer_id
JOIN services        s  ON s.customer_id        = c.customer_id
JOIN contract_types  ct ON ct.contract_type_id  = a.contract_type_id
JOIN payment_methods pm ON pm.payment_method_id = a.payment_method_id
WHERE s.internet_service = 'Fiber optic'
  AND ct.name = 'Month-to-month'
  AND pm.name = 'Electronic check'
  AND s.tech_support = false
ORDER BY c.customer_id;
