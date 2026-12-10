-- Q1 JSONB: the same feature table extracted from documents (no JOINs, but JSON parsing per row)
SELECT
    customer_id,
    doc->>'gender'                                                        AS gender,
    (doc->>'senior_citizen')::boolean::int                                AS senior_citizen,
    (doc->>'partner')::boolean::int                                       AS partner,
    (doc->>'dependents')::boolean::int                                    AS dependents,
    (doc->'account'->>'tenure_months')::int                               AS tenure_months,
    (doc->'account'->>'monthly_charges')::float8                          AS monthly_charges,
    (doc->'account'->>'total_charges')::float8                            AS total_charges,
    doc->'account'->>'contract'                                           AS contract,
    doc->'account'->>'payment_method'                                     AS payment_method,
    (doc->'account'->>'paperless_billing')::boolean::int                  AS paperless_billing,
    (doc->'services'->>'phone_service')::boolean::int                     AS phone_service,
    COALESCE((doc->'services'->>'multiple_lines')::boolean, false)::int    AS multiple_lines,
    doc->'services'->>'internet_service'                                  AS internet_service,
    COALESCE((doc->'services'->>'online_security')::boolean, false)::int   AS online_security,
    COALESCE((doc->'services'->>'online_backup')::boolean, false)::int     AS online_backup,
    COALESCE((doc->'services'->>'device_protection')::boolean, false)::int AS device_protection,
    COALESCE((doc->'services'->>'tech_support')::boolean, false)::int      AS tech_support,
    COALESCE((doc->'services'->>'streaming_tv')::boolean, false)::int      AS streaming_tv,
    COALESCE((doc->'services'->>'streaming_movies')::boolean, false)::int  AS streaming_movies,
    (doc->>'churn')::boolean::int                                         AS churn
FROM customer_documents
ORDER BY customer_id;
