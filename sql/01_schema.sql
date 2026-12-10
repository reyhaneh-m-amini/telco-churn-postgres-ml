-- =====================================================================
-- 01_schema.sql : normalized relational schema for the Telco churn data
-- =====================================================================
-- Design (3NF):
--   contract_types, payment_methods : lookup tables (each name stored once)
--   customers  : who the customer is + the label we predict (churn)
--   accounts   : billing/contract facts, 1:1 with customers
--   services   : subscribed services, 1:1 with customers
--   model_runs : one row per trained model (metrics)
--   predictions: one row per (model run, test customer)
--
-- "No internet service" / "No phone service" in the CSV are NOT stored:
-- they only repeat internet_service = 'No' / phone_service = false.
-- Instead the dependent columns are NULL (= not applicable), enforced by CHECKs.
-- Every statement is idempotent (IF NOT EXISTS), so this file can be re-run safely.

-- ---------- lookup tables ----------
CREATE TABLE IF NOT EXISTS contract_types (
    contract_type_id  smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name              text NOT NULL UNIQUE          -- 'Month-to-month', 'One year', 'Two year'
);

CREATE TABLE IF NOT EXISTS payment_methods (
    payment_method_id smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name              text    NOT NULL UNIQUE,      -- e.g. 'Electronic check'
    is_automatic      boolean NOT NULL              -- derived from '(automatic)' in the name
);

-- ---------- core entities ----------
CREATE TABLE IF NOT EXISTS customers (
    customer_id     varchar(10) PRIMARY KEY,        -- natural key from the dataset, e.g. '7590-VHVEG'
    gender          text    NOT NULL CHECK (gender IN ('Male', 'Female')),
    senior_citizen  boolean NOT NULL,
    partner         boolean NOT NULL,
    dependents      boolean NOT NULL,
    churn           boolean NOT NULL                -- target label
);

CREATE TABLE IF NOT EXISTS accounts (
    customer_id       varchar(10) PRIMARY KEY
                      REFERENCES customers(customer_id) ON DELETE CASCADE,
    tenure_months     integer  NOT NULL CHECK (tenure_months >= 0),
    contract_type_id  smallint NOT NULL REFERENCES contract_types(contract_type_id),
    payment_method_id smallint NOT NULL REFERENCES payment_methods(payment_method_id),
    paperless_billing boolean  NOT NULL,
    monthly_charges   numeric(8,2)  NOT NULL CHECK (monthly_charges >= 0),
    total_charges     numeric(10,2) CHECK (total_charges >= 0)  -- NULL = not billed yet (tenure 0)
);

CREATE TABLE IF NOT EXISTS services (
    customer_id       varchar(10) PRIMARY KEY
                      REFERENCES customers(customer_id) ON DELETE CASCADE,
    phone_service     boolean NOT NULL,
    multiple_lines    boolean,                      -- NULL when phone_service = false
    internet_service  text    NOT NULL CHECK (internet_service IN ('DSL', 'Fiber optic', 'No')),
    online_security   boolean,                      -- the six add-ons below are
    online_backup     boolean,                      -- NULL when internet_service = 'No'
    device_protection boolean,
    tech_support      boolean,
    streaming_tv      boolean,
    streaming_movies  boolean,
    -- "not applicable" must be NULL, and applicable must be NOT NULL:
    CONSTRAINT chk_phone_lines CHECK ((phone_service) = (multiple_lines IS NOT NULL)),
    CONSTRAINT chk_internet_addons CHECK (
        (internet_service <> 'No') = (online_security   IS NOT NULL) AND
        (internet_service <> 'No') = (online_backup     IS NOT NULL) AND
        (internet_service <> 'No') = (device_protection IS NOT NULL) AND
        (internet_service <> 'No') = (tech_support      IS NOT NULL) AND
        (internet_service <> 'No') = (streaming_tv      IS NOT NULL) AND
        (internet_service <> 'No') = (streaming_movies  IS NOT NULL))
);

-- Foreign-key columns are not indexed automatically in PostgreSQL.
CREATE INDEX IF NOT EXISTS idx_accounts_contract ON accounts(contract_type_id);
CREATE INDEX IF NOT EXISTS idx_accounts_payment  ON accounts(payment_method_id);

-- ---------- ML results ----------
CREATE TABLE IF NOT EXISTS model_runs (
    run_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    model_name    text        NOT NULL,             -- 'logistic_regression', ...
    created_at    timestamptz NOT NULL DEFAULT now(),
    params        jsonb       NOT NULL DEFAULT '{}', -- hyper-parameters used
    train_rows    integer     NOT NULL,
    test_rows     integer     NOT NULL,
    accuracy      numeric(6,4) NOT NULL,
    precision     numeric(6,4) NOT NULL,            -- for the positive class churn = true
    recall        numeric(6,4) NOT NULL,
    f1            numeric(6,4) NOT NULL,
    roc_auc       numeric(6,4),
    train_seconds numeric(10,3)
);

CREATE TABLE IF NOT EXISTS predictions (
    run_id            bigint      NOT NULL REFERENCES model_runs(run_id) ON DELETE CASCADE,
    customer_id       varchar(10) NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    predicted_churn   boolean     NOT NULL,
    churn_probability numeric(5,4) CHECK (churn_probability BETWEEN 0 AND 1),
    PRIMARY KEY (run_id, customer_id)
    -- the actual label is NOT copied here: JOIN customers to get it (no redundancy)
);
CREATE INDEX IF NOT EXISTS idx_predictions_customer ON predictions(customer_id);
