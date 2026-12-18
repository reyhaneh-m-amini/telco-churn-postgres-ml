# Predicting Customer Churn Inside PostgreSQL: Letting the Database and the Model Talk to Each Other

*Reyhaneh Mobasher Amini · Student number 240408935 · Database Management Systems, final project*
*Code: https://github.com/reyhaneh-m-amini/telco-churn-postgres-ml*

<!-- MEDIUM: upload docs/architecture.png here as the cover image -->

Most machine learning tutorials start with `pd.read_csv()`. The database is nowhere in sight, and the model's results end up in a notebook that nobody queries again. For my Database Management Systems course I built the opposite: a churn predictor where **data flows from PostgreSQL into the model, and the model's results flow back into PostgreSQL.**

This post covers the design, the results, and an experiment I ran along the way: does storing the same data as relational tables or as JSON documents change how fast it can be processed?

## The problem

A telecom company loses revenue every time a customer cancels. Retaining a customer is cheaper than finding a new one, but you need to know *who* is about to leave. The project predicts, for each of 7,043 customers in the Kaggle *Telco Customer Churn* dataset, whether they will churn.

The technical question I wanted to answer: **how do you integrate a model with a database so data moves both ways, and does the data structure (tables vs JSON) matter for performance?**

I chose PostgreSQL because it lets me test both designs in a single engine: strict relational tables with constraints, and the `jsonb` type with GIN indexes. Same engine, same machine, so the database is not a variable.

## Architecture

![Architecture diagram](https://raw.githubusercontent.com/reyhaneh-m-amini/telco-churn-postgres-ml/main/docs/architecture.png)

Everything runs on one machine:

- **PostgreSQL 17** in a Docker container, with a named volume so data survives restarts, bound to localhost only.
- **Python 3.14** scripts (SQLAlchemy, psycopg 3, pandas, scikit-learn) for import, training and benchmarking.
- **Streamlit** dashboard that reads results from PostgreSQL.

The flow has five steps:

1. The CSV is read **once**, loaded into a staging table with `COPY`, and converted into clean tables with SQL.
2. The training script runs a SQL query (a four-table join) to get one row per customer.
3. Models are trained and evaluated.
4. Metrics and every test-set prediction are `INSERT`ed back into PostgreSQL.
5. The dashboard queries those tables to show metrics, a confusion matrix and the highest-risk customers.

After step 1, no script touches the CSV again.

## The data model

I normalized the data to third normal form:

- `customers`: demographics and the label we predict (`churn`)
- `accounts`: tenure, contract, payment, charges (one-to-one with customers)
- `services`: phone, internet and add-on flags (one-to-one)
- `contract_types` and `payment_methods`: lookup tables so each name is stored once
- `model_runs` and `predictions`: where the ML output goes

A few decisions I'm happy with:

- **Real types instead of "Yes"/"No" strings.** Booleans and `numeric(8,2)` for money let the database validate the data.
- **No "No internet service" text.** In the CSV, six columns repeat "No internet service" whenever the customer has no internet. That is redundant. I store `NULL` ("not applicable") and use `CHECK` constraints so the add-ons are `NULL` exactly when the internet service is `No`.
- **Predictions don't copy the true label.** It is read by joining `customers`, so there is one source of truth.
- **Hyper-parameters stored as `jsonb`** in `model_runs`, since every algorithm has different ones.
- **Indexes on foreign keys**, because PostgreSQL doesn't create them automatically.

## From SQL to a trained model

Features come straight from the database with SQL. Preprocessing happens in a scikit-learn `Pipeline`, fitted on the training data only so nothing leaks from the test set:

- The 11 missing `total_charges` values belong to customers with tenure 0, who were never billed. I set them to 0 instead of using a mean, which would invent charges that never happened.
- Numeric columns are standardized (kNN and logistic regression need this).
- Categorical columns are one-hot encoded.

I trained Logistic Regression, a Random Forest and kNN, plus a majority-class baseline for reference, using a stratified 80/20 split (5,634 train, 1,409 test).

## Results

Churn is the positive class. On the test set:

- **Baseline (always "no churn"):** accuracy 0.735, recall 0.000, F1 0.000
- **Logistic Regression:** accuracy 0.740, precision 0.507, recall **0.786**, F1 0.616, ROC-AUC 0.843
- **Random Forest:** accuracy 0.769, precision 0.548, recall 0.754, F1 **0.634**, ROC-AUC **0.845**
- **kNN (k=15):** accuracy **0.773**, precision 0.583, recall 0.505, F1 0.542, ROC-AUC 0.805

The most important line is the first one. A model that never predicts churn scores **73.5% accuracy** while finding zero churners. Accuracy alone would have hidden that, which is why precision, recall and F1 on the churn class matter.

Random Forest has the best F1. Logistic Regression finds the most churners and trains in 0.07 seconds (the forest needs 1.25 s). kNN has the highest accuracy but misses half of the people who leave, so it is the weakest choice if the goal is to find them.

SQL also gave useful insight before any model was trained. Month-to-month customers churn at **42.7%**, compared with 2.8% on two-year contracts. Fiber-optic customers churn at 41.9%, and churn drops from 48% in the first year of tenure to under 10% after four years.

## The experiment: tables vs JSON documents

I rebuilt the same data as one JSONB document per customer, with a GIN index, and compared four paired queries (100 timed runs each, after warm-up, measured with `pg_stat_statements`):

- **Full table for ML training (7,043 rows):** relational 41.1 ms, JSONB 44.4 ms. Essentially a tie.
- **Point lookup of one customer:** relational 0.022 ms, JSONB 0.013 ms. Both are tiny. **But without the index, JSONB took 1.68 ms, 76 times slower.**
- **Churn rate per contract (aggregate):** relational 4.83 ms, JSONB 4.50 ms. A tie.
- **Filter on four attributes (1,138 rows):** relational 8.29 ms, JSONB 4.73 ms. JSONB wins by about 43%.

Storage: the relational design takes **2.6 MB** and the JSONB design **6.2 MB** (2.4x), because every document repeats its keys and the contract and payment names.

What I take from this:

- For **model preparation**, the data structure barely matters. Reading the whole table is dominated by moving 7,043 rows, not by joins.
- JSONB wins when a query would otherwise need several joins, because a document is already denormalized. But it only works well *with the right index*.
- JSONB costs more space and loses the constraints, so data quality rules must move into the application.

My conclusion: the relational schema is the better system of record, and JSONB is a good read-optimized copy for fetching whole customer profiles.

## Strengths, weaknesses, next steps

**What works:** a real two-way flow (the CSV is used once), integrity enforced by the database, a reproducible setup (fixed seed, deterministic ordering, Dockerized database), and every model run stored with its parameters, so runs can be compared with plain SQL.

**Limitations:** one dataset and one random split, with no cross-validation or hyper-parameter search, so the gap between Logistic Regression and Random Forest isn't statistically proven. Precision is only 0.51 to 0.58, so many flagged customers wouldn't actually leave. Only test-set customers are scored, and the benchmark is small and on one machine.

**Next steps:** cross-validation and threshold tuning, scoring all customers on a schedule, a prediction API, and re-running the benchmark on a much larger table.

At this size a single PostgreSQL instance is more than enough. For millions of rows I would look at partitioning, read replicas and materialized views for feature extraction, while keeping training outside the database.

## Try it yourself

The full code, SQL files, results and setup instructions are in the repository:
**https://github.com/reyhaneh-m-amini/telco-churn-postgres-ml**

```
docker compose up -d
python -m churn.import_csv
python -m churn.train
streamlit run streamlit_app.py
```

## References

1. E. F. Codd, "A relational model of data for large shared data banks," *Communications of the ACM*, vol. 13, no. 6, pp. 377-387, 1970.
2. The PostgreSQL Global Development Group, "JSON Types," *PostgreSQL 17 Documentation*. https://www.postgresql.org/docs/17/datatype-json.html
3. The PostgreSQL Global Development Group, "GIN Indexes," *PostgreSQL 17 Documentation*. https://www.postgresql.org/docs/17/gin.html
4. F. Pedregosa et al., "Scikit-learn: Machine learning in Python," *Journal of Machine Learning Research*, vol. 12, pp. 2825-2830, 2011.
5. BlastChar, "Telco Customer Churn," Kaggle. https://www.kaggle.com/datasets/blastchar/telco-customer-churn
6. The PostgreSQL Global Development Group, "pg_stat_statements," *PostgreSQL 17 Documentation*. https://www.postgresql.org/docs/17/pgstatstatements.html
