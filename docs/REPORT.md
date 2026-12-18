# Predicting Customer Churn Inside PostgreSQL: A Two-Way Database and Machine Learning Pipeline

**Course:** Database Management Systems
**Project:** Database and Machine Learning Integration
**Name:** Reyhaneh Mobasher Amini
**Student number:** 240408935
**Repository:** https://github.com/reyhaneh-m-amini/telco-churn-postgres-ml

---

## Abstract

This project builds a customer churn classifier that is integrated with a database instead of working from a CSV file. The Kaggle *Telco Customer Churn* dataset (7,043 customers) is imported once into a normalized PostgreSQL 17 schema. Training features are retrieved with a SQL query, preprocessed in a scikit-learn pipeline, and used to train Logistic Regression, Random Forest and kNN classifiers against a majority-class baseline. Metrics and all 5,636 test-set predictions are written back to PostgreSQL (`model_runs`, `predictions`), and a Streamlit dashboard reads them from there. The mechanism examined is the effect of data structure on processing: the same data is also stored as one JSONB document per customer with a GIN index, and four paired queries are benchmarked against the relational design.

Key findings: Random Forest gave the best F1 (0.634, ROC-AUC 0.845) and Logistic Regression the best recall (0.786); the baseline reaches 73.5% accuracy while detecting no churners, which shows why accuracy alone is misleading. For the database comparison, JSONB with a GIN index was faster on a selective multi-attribute filter (0.57x the relational time) and comparable on aggregation and point lookup, but it used 2.4x the storage and the same point lookup without an index was 76x slower. Reading the full table for model training cost about the same in both designs.

## 1. Introduction

**Problem.** Telecom companies lose revenue when customers cancel. Contacting customers who are likely to leave is cheaper than acquiring new ones, but it needs a ranked list of at-risk customers. The project predicts, for each customer, whether they will churn.

**Technical question.** How should a machine learning model be integrated with a database so that data flows in both directions (database to model, model to database), and does the way the data is structured (relational tables or JSON documents) change processing time?

**Why PostgreSQL.** PostgreSQL is a mature open-source relational system used in production for transactional and analytical workloads. It offers strict typing, constraints and joins for the relational design, and the `jsonb` type with GIN indexes for the document design, so both structures can be compared in one engine and one set of hardware. That removes the engine as a variable in the comparison.

**Background.**
- *Relational model and normalization* [1]: data is split into tables so each fact is stored once; third normal form removes redundancy and update anomalies. Reading a whole entity requires joins.
- *Document model*: a customer is one self-contained JSON document. Reads need no joins, but values are repeated in every document.
- *JSONB and GIN*: PostgreSQL stores JSON in a decomposed binary form; a GIN index on it supports containment queries (`@>`) [2][3].
- *Supervised classification*: a model learns a mapping from features to a label (churn yes/no) on a training set and is judged on unseen test data. Precision is the share of predicted churners who really churn; recall is the share of real churners that are found; F1 is their harmonic mean [4].

## 2. System Architecture

![Architecture](architecture.svg)

The system is a single-machine application (not distributed) with no cache layer.

| Component | Technology | Role |
|---|---|---|
| Database | PostgreSQL 17.12 in Docker, named volume, `pg_stat_statements` | Stores data, model metrics and predictions |
| Data access | SQLAlchemy 2.1, psycopg 3.3 | Python to PostgreSQL |
| ML | scikit-learn 1.10, pandas 3.1 | Preprocessing, training, evaluation |
| Client | Streamlit 1.68 | Dashboard on HTTP port 8501 |

**Data flow.**
1. `import_csv.py` reads the CSV once, `COPY`s it into a temporary staging table (all text), and `sql/02_import_transform.sql` converts types and fills the normalized tables.
2. `train.py` runs `sql/queries/training_features.sql` (a 4-table join) and loads the result into a DataFrame. No CSV is read after the import.
3. Models are trained and evaluated; metrics and predictions are inserted into `model_runs` and `predictions` in one transaction.
4. The dashboard queries those tables (joined with the customer tables) to show metrics, a confusion matrix computed in SQL, and the highest-risk customers.

**Protocols.** PostgreSQL wire protocol over TCP, bound to `127.0.0.1:5432` only. Browser to dashboard is HTTP.

## 3. Database Design

PostgreSQL is relational, so the main design is a normalized schema (`sql/01_schema.sql`); an alternative document design is built from it for the comparison. See `docs/er_diagram.mmd` for the ER diagram.

### 3.1 Relational design (third normal form)

| Table | Key | Content |
|---|---|---|
| `contract_types` | `contract_type_id` (identity) | Lookup: Month-to-month, One year, Two year |
| `payment_methods` | `payment_method_id` | Lookup; `is_automatic` derived from the name |
| `customers` | `customer_id` varchar(10) | gender, senior_citizen, partner, dependents, **churn** (label) |
| `accounts` | `customer_id` (PK and FK, 1:1) | tenure_months, contract and payment FKs, paperless_billing, monthly_charges, total_charges |
| `services` | `customer_id` (PK and FK, 1:1) | phone_service, internet_service, and add-on flags |
| `model_runs` | `run_id` (identity) | model name, `params` JSONB, row counts, accuracy, precision, recall, F1, ROC-AUC, train seconds |
| `predictions` | (`run_id`, `customer_id`) | predicted_churn, churn_probability |

**Design decisions and rationale.**
- *Lookup tables* store each contract and payment name once, which removes the repeated strings and prevents spelling variants.
- *Real types*: booleans instead of "Yes"/"No" text, `numeric(8,2)` for money, so the database validates the data and no string comparison is needed.
- *"No internet service" and "No phone service" are not stored.* They only repeat `internet_service = 'No'` or `phone_service = false`. The dependent columns are `NULL` (not applicable), and CHECK constraints (`chk_phone_lines`, `chk_internet_addons`) enforce that the add-ons are `NULL` exactly when the parent service is absent.
- *`total_charges` is NULL for the 11 customers with tenure 0* (nothing billed yet); a CHECK keeps it non-negative.
- *`predictions` does not copy the true label*; it is obtained by joining `customers`, so there is one source of truth.
- *`params` as JSONB* in `model_runs`: hyper-parameters differ per algorithm, so a flexible column avoids a table per model.
- *Indexes:* primary keys give B-tree indexes; PostgreSQL does not index foreign keys automatically, so `idx_accounts_contract`, `idx_accounts_payment` and `idx_predictions_customer` were added for joins and for looking up all runs of a customer.

### 3.2 Document design (JSONB)

`customer_documents(customer_id, doc jsonb)` holds one nested document per customer (`account` and `services` sub-objects, contract and payment names copied in). It is built from the relational tables by `sql/03_jsonb.sql`, so both designs hold identical data. A GIN index with `jsonb_path_ops` supports containment filters; `customer_id` is kept as a real column so key lookups use the B-tree primary key.

## 4. Implementation and Setup

**Software versions:** Docker 29.10, PostgreSQL 17.12, Python 3.14.10, pandas 3.1.2, NumPy 2.5.5, scikit-learn 1.10.0, SQLAlchemy 2.1.10, psycopg 3.3.10, Streamlit 1.68.0. The full step-by-step commands are in the repository `README.md`:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # set your own password
docker compose up -d                 # PostgreSQL 17
python -m churn.import_csv           # one-time import (CSV from Kaggle in data/)
python -m churn.train                # train, evaluate, save to PostgreSQL
python -m churn.build_jsonb && python -m churn.benchmark --reps 100
streamlit run streamlit_app.py
```

**Configuration.** `docker-compose.yml` starts `postgres:17` with `shared_preload_libraries=pg_stat_statements`, a named volume `churn_pgdata` so data survives restarts, a health check, and the port published on localhost only. Credentials are read from `.env`, which is git-ignored.

### 4.1 Data retrieval, preprocessing, model

**Retrieval.** One SQL query joins the five tables into one row per customer, casts booleans to 0/1 and orders by `customer_id` so the split is reproducible.

**Preprocessing** (in a scikit-learn `Pipeline`, fitted on the training split only, so nothing leaks from the test set):
- missing `total_charges` is set to 0 (these customers have tenure 0, so nothing was billed; a mean would invent charges);
- numeric columns (`tenure_months`, `monthly_charges`, `total_charges`) are standardized, which kNN and Logistic Regression need;
- `internet_service`, `contract`, `payment_method` are one-hot encoded; `gender` becomes one 0/1 column;
- 12 binary columns pass through unchanged.

**Algorithms.** Logistic Regression (balanced class weights), Random Forest (300 trees, min leaf 5, balanced), kNN (k = 15, distance-weighted) and a majority-class baseline for reference.

**Train and test.** Stratified 80/20 split (5,634 train, 1,409 test, churn rate 26.5% in both) with `random_state = 42`.

**Write-back.** Each model's metrics go into `model_runs` and its 1,409 predictions (label and churn probability) into `predictions`, all runs in one transaction. The dashboard then reads them with SQL.

## 5. Results

### 5.1 Exploratory SQL

| Contract | Customers | Churn rate |
|---|---|---|
| Month-to-month | 3,875 | 42.7% |
| One year | 1,473 | 11.3% |
| Two year | 1,695 | 2.8% |

Fiber-optic customers churn at 41.9% (DSL 19.0%, no internet 7.4%), and churn falls from 48.3% in the first year of tenure to 9.6% after four years.

### 5.2 Model performance (test set, churn = positive class)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|---|
| Majority baseline | 0.7346 | 0.0000 | 0.0000 | 0.0000 | 0.5000 | 0 | 0 | 374 | 1035 |
| Logistic Regression | 0.7402 | 0.5069 | 0.7861 | 0.6164 | 0.8433 | 294 | 286 | 80 | 749 |
| Random Forest | 0.7693 | 0.5476 | 0.7540 | 0.6344 | 0.8447 | 282 | 233 | 92 | 802 |
| kNN | 0.7729 | 0.5833 | 0.5053 | 0.5415 | 0.8048 | 189 | 135 | 185 | 900 |

The baseline's 73.5% accuracy comes from the 73.5% of customers who do not churn, so a model must be judged by precision, recall and F1 on the churn class. Random Forest has the best F1 and ROC-AUC. Logistic Regression finds the most churners (recall 0.79) and is by far the cheapest to train (0.07 s compared with 1.25 s). kNN has the highest accuracy but misses half of the churners, which makes it the weakest choice if the goal is to find them. The business trade-off is explicit: each false positive costs one unnecessary retention offer, each false negative a lost customer, so recall-oriented models are preferable when offers are cheap.

### 5.3 Effect of data structure: relational vs JSONB

100 timed runs per query after 5 warm-up runs; server time is the mean from `pg_stat_statements` (`results/benchmark.md`).

| Query | Relational (ms) | JSONB (ms) | JSONB / relational |
|---|---|---|---|
| Q1 Full feature table, 7,043 rows (ML input) | 41.13 | 44.44 | 1.08 |
| Q2 Point lookup of one customer | 0.022 | 0.013 | 0.59 |
| Q2 same, JSONB **without** index | 0.022 | 1.68 | 76.4 |
| Q3 Churn rate per contract (aggregate) | 4.83 | 4.50 | 0.93 |
| Q4 Filter on 4 attributes (1,138 rows) | 8.29 | 4.73 | 0.57 |

| Design | Table (KB) | Indexes (KB) | Total (KB) |
|---|---|---|---|
| Relational, 5 tables | 1,432 | 1,160 | 2,592 |
| JSONB document table | 4,680 | 1,512 | 6,192 |

**Discussion.**
- *Model training input (Q1):* there is no meaningful difference (about 8% slower for JSONB). Reading everything for training is dominated by transferring 7,043 rows, not by joins, so the data structure barely affects model preparation time.
- *Selective filter (Q4):* JSONB was faster because the relational plan has to join `services`, `accounts` and `customers`, whereas one GIN lookup returns whole documents. The speed comes from denormalization.
- *Index dependence (Q2):* the document design is only competitive when indexed; without an index PostgreSQL scans and parses all 7,043 documents (a 76x slowdown, see `results/plans/q2_jsonb_noindex.txt`).
- *Storage:* repeating keys and names in every document costs 2.4x the space, and the schema has no constraints, so data quality rules (e.g. add-ons must be NULL without internet) would have to be enforced by the application.

The relational design is therefore the better system of record, and JSONB is a reasonable read-optimized copy for fetching whole customer profiles.

## 6. Conclusion and Evaluation

**Outcome.** The project meets the integration requirement: data is read directly from PostgreSQL by SQL, the model's metrics and predictions are saved back into the database, and the interface reads them from the database. Both data designs were compared with measured numbers.

**Strengths.**
- A genuine two-way data flow, with the CSV used only once.
- Integrity enforced in the database (types, FKs, CHECK constraints).
- Reproducible: deterministic ordering, fixed seed, fully containerized database, scripted setup.
- Every model run is stored with its parameters, so runs can be compared over time with plain SQL.

**Weaknesses.**
- One dataset and one random split; no cross-validation or hyper-parameter search, so small differences between Logistic Regression and Random Forest are not statistically established.
- Precision is only 0.51 to 0.58, so many flagged customers would not have churned.
- Predictions are batch-computed for the test split only; there is no scoring of new customers through an API.
- The benchmark is on a small table (7,043 rows) on one machine, so absolute times will not transfer to large data.

**Improvements.** Add cross-validation and threshold tuning, score all customers (not only the test set) on a schedule, expose a prediction API, add a `customers_new` ingestion path, and re-run the benchmark on a larger synthetic table.

**Scalability and real-world use.** At this size a single PostgreSQL instance is more than sufficient. For millions of rows the relational design scales with partitioning and read replicas, feature extraction could be moved into materialized views, and training would stay outside the database. Before real use, the model would need monitoring for drift, access control on the prediction tables, and a retention policy for old `model_runs`.

## References

[1] E. F. Codd, "A relational model of data for large shared data banks," *Communications of the ACM*, vol. 13, no. 6, pp. 377-387, 1970.

[2] The PostgreSQL Global Development Group, "JSON Types," *PostgreSQL 17 Documentation*. https://www.postgresql.org/docs/17/datatype-json.html

[3] The PostgreSQL Global Development Group, "GIN Indexes," *PostgreSQL 17 Documentation*. https://www.postgresql.org/docs/17/gin.html

[4] F. Pedregosa et al., "Scikit-learn: Machine learning in Python," *Journal of Machine Learning Research*, vol. 12, pp. 2825-2830, 2011.

[5] BlastChar, "Telco Customer Churn," Kaggle dataset. https://www.kaggle.com/datasets/blastchar/telco-customer-churn

[6] The PostgreSQL Global Development Group, "pg_stat_statements," *PostgreSQL 17 Documentation*. https://www.postgresql.org/docs/17/pgstatstatements.html
