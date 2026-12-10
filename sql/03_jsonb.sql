-- =====================================================================
-- 03_jsonb.sql : the same data as one JSONB document per customer
-- =====================================================================
-- Built FROM the relational tables (not from the CSV). The document is
-- denormalized: contract and payment method names are copied into every
-- document, so no JOINs are needed to read a customer back.
--
-- Example document:
-- { "customer_id": "7590-VHVEG", "gender": "Female", "senior_citizen": false,
--   "partner": true, "dependents": false, "churn": false,
--   "account":  { "tenure_months": 1, "contract": "Month-to-month",
--                 "payment_method": "Electronic check", "payment_automatic": false,
--                 "paperless_billing": true, "monthly_charges": 29.85, "total_charges": 29.85 },
--   "services": { "phone_service": false, "multiple_lines": null, "internet_service": "DSL",
--                 "online_security": false, "online_backup": true, ... } }

CREATE TABLE IF NOT EXISTS customer_documents (
    customer_id varchar(10) PRIMARY KEY,   -- kept as a column so key lookups use the B-tree index
    doc         jsonb NOT NULL
);

TRUNCATE customer_documents;               -- rebuildable at any time from the relational tables

INSERT INTO customer_documents (customer_id, doc)
SELECT c.customer_id,
       jsonb_build_object(
           'customer_id',    c.customer_id,
           'gender',         c.gender,
           'senior_citizen', c.senior_citizen,
           'partner',        c.partner,
           'dependents',     c.dependents,
           'churn',          c.churn,
           'account', jsonb_build_object(
               'tenure_months',     a.tenure_months,
               'contract',          ct.name,
               'payment_method',    pm.name,
               'payment_automatic', pm.is_automatic,
               'paperless_billing', a.paperless_billing,
               'monthly_charges',   a.monthly_charges,
               'total_charges',     a.total_charges),        -- SQL NULL -> JSON null
           'services', jsonb_build_object(
               'phone_service',     s.phone_service,
               'multiple_lines',    s.multiple_lines,
               'internet_service',  s.internet_service,
               'online_security',   s.online_security,
               'online_backup',     s.online_backup,
               'device_protection', s.device_protection,
               'tech_support',      s.tech_support,
               'streaming_tv',      s.streaming_tv,
               'streaming_movies',  s.streaming_movies))
FROM customers c
JOIN accounts        a  ON a.customer_id        = c.customer_id
JOIN services        s  ON s.customer_id        = c.customer_id
JOIN contract_types  ct ON ct.contract_type_id  = a.contract_type_id
JOIN payment_methods pm ON pm.payment_method_id = a.payment_method_id;

-- GIN index: speeds up containment searches like  doc @> '{"account": {"contract": "Two year"}}'
-- jsonb_path_ops is smaller and faster than the default opclass, but only supports @>.
CREATE INDEX IF NOT EXISTS idx_customer_documents_doc
    ON customer_documents USING gin (doc jsonb_path_ops);

ANALYZE customer_documents;   -- refresh planner statistics
