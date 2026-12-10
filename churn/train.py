"""Train and evaluate churn classifiers on data read from PostgreSQL.

Usage:  python -m churn.train

Steps
 1. Retrieve features with SQL (sql/queries/training_features.sql). No CSV.
 2. Stratified 80/20 train/test split (keeps the ~26.5% churn rate in both parts).
 3. Preprocess in a scikit-learn Pipeline: impute -> scale numeric, one-hot categorical.
 4. Train Logistic Regression, Random Forest, kNN (+ a majority-class baseline).
 5. Evaluate accuracy, precision, recall, F1 (churn = positive class), ROC-AUC.
 6. Write metrics to model_runs and test-set predictions to predictions (one transaction).
"""
import json
import time

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy import insert, text, table, column

from churn.db import PROJECT_ROOT, get_engine, read_sql_file

RANDOM_STATE = 42
TEST_SIZE = 0.2

NUMERIC = ["tenure_months", "monthly_charges", "total_charges"]
CATEGORICAL = ["gender", "internet_service", "contract", "payment_method"]
BINARY = ["senior_citizen", "partner", "dependents", "paperless_billing", "phone_service",
          "multiple_lines", "online_security", "online_backup", "device_protection",
          "tech_support", "streaming_tv", "streaming_movies"]   # already 0/1 from SQL
TARGET = "churn"


def load_features() -> pd.DataFrame:
    """Step 1: read the training data from PostgreSQL with SQL."""
    with get_engine().connect() as conn:
        return pd.read_sql(text(read_sql_file("queries/training_features.sql")), conn)


def build_preprocessor() -> ColumnTransformer:
    """Step 3: preprocessing that is fitted on the TRAINING data only (no leakage)."""
    numeric = Pipeline([
        # The 11 NULL total_charges belong to customers with tenure 0: nothing billed yet,
        # so 0 is the correct value (a mean/median would invent charges that never happened).
        ("impute", SimpleImputer(strategy="constant", fill_value=0.0)),
        ("scale", StandardScaler()),           # mean 0, std 1: needed by kNN and LogReg
    ])
    return ColumnTransformer([
        ("num", numeric, NUMERIC),
        # drop="if_binary": gender becomes one 0/1 column; the others get one column per value
        ("cat", OneHotEncoder(drop="if_binary", handle_unknown="ignore"), CATEGORICAL),
        ("bin", "passthrough", BINARY),
    ])


def build_models() -> dict:
    """Step 4. class_weight='balanced' makes mistakes on the rare churn class cost more."""
    return {
        "baseline_majority": DummyClassifier(strategy="most_frequent"),
        "logistic_regression": LogisticRegression(max_iter=1000, class_weight="balanced"),
        "random_forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=5, class_weight="balanced",
            random_state=RANDOM_STATE, n_jobs=-1),
        # kNN has no class_weight option; distance weighting lets closer neighbours count more.
        "knn": KNeighborsClassifier(n_neighbors=15, weights="distance"),
    }


def evaluate(y_true, y_pred, y_proba) -> dict:
    """Step 5. zero_division=0: the baseline never predicts churn, so its precision is 0."""
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "roc_auc": roc_auc_score(y_true, y_proba),
    }


def save_run(conn, name, model, metrics, n_train, n_test, seconds, ids, y_pred, y_proba) -> int:
    """Step 6: INSERT one model_runs row, then its predictions; returns the new run_id."""
    run_id = conn.execute(
        text("""INSERT INTO model_runs (model_name, params, train_rows, test_rows, accuracy,
                                        precision, recall, f1, roc_auc, train_seconds)
                VALUES (:name, CAST(:params AS jsonb), :n_train, :n_test, :accuracy,
                        :precision, :recall, :f1, :roc_auc, :seconds)
                RETURNING run_id"""),
        {"name": name, "n_train": n_train, "n_test": n_test, "seconds": round(seconds, 3),
         "params": json.dumps({**model.get_params(), "test_size": TEST_SIZE,
                               "split_random_state": RANDOM_STATE}, default=str),
         **{k: round(v, 4) for k, v in metrics.items()}},
    ).scalar_one()

    predictions = table("predictions", column("run_id"), column("customer_id"),
                        column("predicted_churn"), column("churn_probability"))
    conn.execute(insert(predictions), [   # executemany: one statement, 1409 parameter sets
        {"run_id": run_id, "customer_id": cid, "predicted_churn": bool(p),
         "churn_probability": round(float(pr), 4)}
        for cid, p, pr in zip(ids, y_pred, y_proba)
    ])
    return run_id


def main() -> None:
    df = load_features()
    print(f"Loaded {len(df)} rows from PostgreSQL; churn rate = {df[TARGET].mean():.3f}; "
          f"NULL total_charges = {df['total_charges'].isna().sum()}")

    X, y = df[NUMERIC + CATEGORICAL + BINARY], df[TARGET]
    X_train, X_test, y_train, y_test, id_train, id_test = train_test_split(
        X, y, df["customer_id"], test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE)
    print(f"Train {len(X_train)} rows (churn {y_train.mean():.3f}), "
          f"test {len(X_test)} rows (churn {y_test.mean():.3f})")

    rows = []
    with get_engine().begin() as conn:   # all runs + predictions commit together
        for name, estimator in build_models().items():
            pipe = Pipeline([("prep", build_preprocessor()), ("model", estimator)])
            start = time.perf_counter()
            pipe.fit(X_train, y_train)
            seconds = time.perf_counter() - start

            y_pred = pipe.predict(X_test)
            y_proba = pipe.predict_proba(X_test)[:, 1]   # probability of churn = 1
            metrics = evaluate(y_test, y_pred, y_proba)
            run_id = save_run(conn, name, estimator, metrics, len(X_train), len(X_test),
                              seconds, id_test, y_pred, y_proba)

            tn, fp, fn, tp = confusion_matrix(y_test, y_pred).ravel()
            rows.append({"run_id": run_id, "model": name, **metrics,
                         "TP": tp, "FP": fp, "FN": fn, "TN": tn, "train_s": seconds})

    results = pd.DataFrame(rows).round(4)
    print("\n" + results.to_string(index=False))
    out = PROJECT_ROOT / "results"
    results.to_csv(out / "metrics.csv", index=False)
    (out / "metrics.md").write_text(
        "## Test-set metrics (positive class = churn)\n\n" + results.to_markdown(index=False) + "\n")
    print(f"\nSaved results to {out}/metrics.csv and metrics.md; rows written to model_runs/predictions.")


if __name__ == "__main__":
    main()
