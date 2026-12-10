-- training_features.sql : one row per customer, rebuilt from the normalized tables.
-- Used by churn/train.py. Booleans are cast to 0/1 here (part of encoding);
-- "not applicable" (NULL) add-ons become 0 = customer does not have the service.
-- total_charges is left NULL on purpose: imputation happens in the ML pipeline.
SELECT
    c.customer_id,
    -- demographics
    c.gender,
    c.senior_citizen::int                    AS senior_citizen,
    c.partner::int                           AS partner,
    c.dependents::int                        AS dependents,
    -- account (lookup names via JOIN)
    a.tenure_months,
    a.monthly_charges::float8                AS monthly_charges,
    a.total_charges::float8                  AS total_charges,
    ct.name                                  AS contract,
    pm.name                                  AS payment_method,
    a.paperless_billing::int                 AS paperless_billing,
    -- services
    s.phone_service::int                     AS phone_service,
    COALESCE(s.multiple_lines,    false)::int AS multiple_lines,
    s.internet_service,
    COALESCE(s.online_security,   false)::int AS online_security,
    COALESCE(s.online_backup,     false)::int AS online_backup,
    COALESCE(s.device_protection, false)::int AS device_protection,
    COALESCE(s.tech_support,      false)::int AS tech_support,
    COALESCE(s.streaming_tv,      false)::int AS streaming_tv,
    COALESCE(s.streaming_movies,  false)::int AS streaming_movies,
    -- label
    c.churn::int                             AS churn
FROM customers       c
JOIN accounts        a  ON a.customer_id        = c.customer_id
JOIN services        s  ON s.customer_id        = c.customer_id
JOIN contract_types  ct ON ct.contract_type_id  = a.contract_type_id
JOIN payment_methods pm ON pm.payment_method_id = a.payment_method_id
ORDER BY c.customer_id;   -- deterministic order -> reproducible train/test split
