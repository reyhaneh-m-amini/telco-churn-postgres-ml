-- =====================================================================
-- 02_import_transform.sql : staging (raw CSV text) -> normalized tables
-- =====================================================================
-- Runs in the same transaction as the COPY into the temp table
-- staging_telco (all columns text). See churn/import_csv.py.

-- Helper: 'Yes' -> true, 'No' -> false, anything else ('No internet service', ...) -> NULL
CREATE FUNCTION pg_temp.yes_no(v text) RETURNS boolean
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE v WHEN 'Yes' THEN true WHEN 'No' THEN false END
$$;

-- 1) lookup tables: each distinct value once
INSERT INTO contract_types (name)
SELECT DISTINCT contract FROM staging_telco ORDER BY contract
ON CONFLICT (name) DO NOTHING;

INSERT INTO payment_methods (name, is_automatic)
SELECT DISTINCT payment_method, payment_method LIKE '%(automatic)%'
FROM staging_telco ORDER BY payment_method
ON CONFLICT (name) DO NOTHING;

-- 2) customers (demographics + label)
INSERT INTO customers (customer_id, gender, senior_citizen, partner, dependents, churn)
SELECT customer_id,
       gender,
       senior_citizen = '1',
       pg_temp.yes_no(partner),
       pg_temp.yes_no(dependents),
       pg_temp.yes_no(churn)
FROM staging_telco;

-- 3) accounts: look up the foreign keys by name; blank TotalCharges -> NULL
INSERT INTO accounts (customer_id, tenure_months, contract_type_id, payment_method_id,
                      paperless_billing, monthly_charges, total_charges)
SELECT s.customer_id,
       s.tenure::integer,
       ct.contract_type_id,
       pm.payment_method_id,
       pg_temp.yes_no(s.paperless_billing),
       s.monthly_charges::numeric,
       NULLIF(trim(s.total_charges), '')::numeric      -- the 11 blank values become NULL
FROM staging_telco s
JOIN contract_types  ct ON ct.name = s.contract
JOIN payment_methods pm ON pm.name = s.payment_method;

-- 4) services: 'No phone service' / 'No internet service' become NULL
INSERT INTO services (customer_id, phone_service, multiple_lines, internet_service,
                      online_security, online_backup, device_protection, tech_support,
                      streaming_tv, streaming_movies)
SELECT customer_id,
       pg_temp.yes_no(phone_service),
       pg_temp.yes_no(multiple_lines),
       internet_service,
       pg_temp.yes_no(online_security),
       pg_temp.yes_no(online_backup),
       pg_temp.yes_no(device_protection),
       pg_temp.yes_no(tech_support),
       pg_temp.yes_no(streaming_tv),
       pg_temp.yes_no(streaming_movies)
FROM staging_telco;
