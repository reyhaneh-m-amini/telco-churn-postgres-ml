# Telco Customer Churn: PostgreSQL + Machine Learning

Database Management Systems final project: **Database and Machine Learning Integration**.

A churn classifier that is wired directly into PostgreSQL. Data is imported into a normalized schema, features are pulled with SQL (never from a CSV), three models are trained and evaluated, and the metrics and every test-set prediction are written back to the database and shown in a dashboard that reads only from PostgreSQL. The project also benchmarks the relational design against a JSONB document design.

![Architecture](docs/architecture.svg)

| Item | Where |
|---|---|
| Full report (Medium-ready) | [docs/REPORT.md](docs/REPORT.md) |
| Architecture diagram | [docs/architecture.svg](docs/architecture.svg), source [docs/architecture.mmd](docs/architecture.mmd) |
| ER diagram | [docs/er_diagram.mmd](docs/er_diagram.mmd) |
| Model metrics | [results/metrics.md](results/metrics.md) |
| Relational vs JSONB benchmark | [results/benchmark.md](results/benchmark.md), plans in `results/plans/` |

## Results (test set, 1409 customers, churn = positive class)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|---|
| Majority baseline | 0.7346 | 0.0000 | 0.0000 | 0.0000 | 0.5000 |
| Logistic Regression | 0.7402 | 0.5069 | 0.7861 | 0.6164 | 0.8433 |
| Random Forest | 0.7693 | 0.5476 | 0.7540 | 0.6344 | 0.8447 |
| kNN (k=15) | 0.7729 | 0.5833 | 0.5053 | 0.5415 | 0.8048 |

Accuracy alone is misleading here (the baseline gets 73% by never predicting churn), so F1 and recall on the churn class are the headline numbers.

## Requirements

- Docker with Compose (PostgreSQL 17 runs in a container)
- Python 3.12 or newer (developed on 3.14)
- The dataset from Kaggle: [Telco Customer Churn](https://www.kaggle.com/datasets/blastchar/telco-customer-churn) (`WA_Fn-UseC_-Telco-Customer-Churn.csv`)

## Run it

```bash
# 1. Python environment
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Configuration: copy the template and choose your own password
cp .env.example .env

# 3. Database
docker compose up -d                       # PostgreSQL 17 with pg_stat_statements
python -m churn.db                         # connectivity check

# 4. Put the Kaggle CSV in data/ then import it ONCE
python -m churn.import_csv                 # creates the schema and loads 7043 customers

# 5. Analysis and ML (all data comes from SQL)
python -m churn.eda                        # exploratory SQL -> results/eda.md
python -m churn.train                      # trains 4 models, saves metrics + predictions to PostgreSQL

# 6. Relational vs JSONB comparison
python -m churn.build_jsonb
python -m churn.benchmark --reps 100

# 7. Dashboard
streamlit run streamlit_app.py             # http://localhost:8501
```

Reset everything with `docker compose down -v` (this deletes the data volume).
Running `churn.train` again adds new `model_runs`; the dashboard always shows the latest run of each model.

## Project layout

```
churn/                        Python package: db helper, import, EDA, training, JSONB build, benchmark
sql/01_schema.sql             normalized schema + ML result tables
sql/02_import_transform.sql   staging -> normalized tables
sql/03_jsonb.sql              JSONB document table + GIN index
sql/queries/                  feature retrieval and EDA queries
sql/benchmark/                paired relational/JSONB benchmark queries
streamlit_app.py              dashboard (reads PostgreSQL only)
docs/                         report and diagrams
results/                      generated metrics, EDA, benchmark, query plans
```

## Security notes

`.env` (credentials) and the raw CSV are git-ignored. The database port is bound to `127.0.0.1` only.
