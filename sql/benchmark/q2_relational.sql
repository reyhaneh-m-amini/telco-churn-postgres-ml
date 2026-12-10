-- Q2 relational: fetch ONE customer with all details (primary-key lookups + 4 JOINs)
SELECT c.*, a.tenure_months, a.monthly_charges, a.total_charges, a.paperless_billing,
       ct.name AS contract, pm.name AS payment_method, s.internet_service, s.tech_support
FROM customers c
JOIN accounts        a  ON a.customer_id        = c.customer_id
JOIN services        s  ON s.customer_id        = c.customer_id
JOIN contract_types  ct ON ct.contract_type_id  = a.contract_type_id
JOIN payment_methods pm ON pm.payment_method_id = a.payment_method_id
WHERE c.customer_id = '7590-VHVEG';
