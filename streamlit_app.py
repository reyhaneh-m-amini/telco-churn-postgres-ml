"""Streamlit dashboard: churn predictions read from PostgreSQL.

Run:  streamlit run streamlit_app.py
Everything on this page comes from SQL queries against model_runs, predictions
and the customer tables; nothing is read from the CSV.
"""
import pandas as pd
import streamlit as st
from sqlalchemy import text

from churn.db import get_engine

st.set_page_config(page_title="Telco Churn Predictions", layout="wide")


@st.cache_data(ttl=60)  # re-query the database at most once a minute
def query(sql: str, **params) -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


# Latest run of every model. DISTINCT ON keeps the first row per model_name in ORDER BY order.
LATEST_RUNS_SQL = """
SELECT DISTINCT ON (model_name)
       run_id, model_name, created_at, accuracy, precision, recall, f1, roc_auc, test_rows
FROM model_runs
ORDER BY model_name, created_at DESC
"""

# Confusion matrix in SQL: the actual label comes from customers (it is not duplicated in predictions).
CONFUSION_SQL = """
SELECT c.churn AS actual_churn, p.predicted_churn, count(*) AS customers
FROM predictions p
JOIN customers c ON c.customer_id = p.customer_id
WHERE p.run_id = :run_id
GROUP BY c.churn, p.predicted_churn
"""

AT_RISK_SQL = """
SELECT p.customer_id,
       p.churn_probability,
       p.predicted_churn,
       c.churn            AS actual_churn,
       ct.name            AS contract,
       pm.name            AS payment_method,
       s.internet_service,
       a.tenure_months,
       a.monthly_charges
FROM predictions p
JOIN customers       c  ON c.customer_id        = p.customer_id
JOIN accounts        a  ON a.customer_id        = p.customer_id
JOIN services        s  ON s.customer_id        = p.customer_id
JOIN contract_types  ct ON ct.contract_type_id  = a.contract_type_id
JOIN payment_methods pm ON pm.payment_method_id = a.payment_method_id
WHERE p.run_id = :run_id
  AND p.churn_probability >= :min_prob
  AND (:contract = 'All' OR ct.name = :contract)
ORDER BY p.churn_probability DESC
LIMIT :limit
"""

st.title("Telco Customer Churn: model predictions")
st.caption("Data source: PostgreSQL (tables model_runs, predictions, customers, accounts, services)")

runs = query(LATEST_RUNS_SQL)
if runs.empty:
    st.warning("No model runs yet. Run `python -m churn.train` first.")
    st.stop()

# ---------------- model comparison ----------------
st.subheader("Model comparison (latest run of each model, test set)")
metric_cols = ["accuracy", "precision", "recall", "f1", "roc_auc"]
runs[metric_cols] = runs[metric_cols].astype(float)
st.dataframe(runs.sort_values("f1", ascending=False), hide_index=True, width="stretch")
st.bar_chart(runs.set_index("model_name")[["accuracy", "precision", "recall", "f1"]],
             stack=False, horizontal=True)
st.info("About 26.5% of customers churn. A model that always answers \"no churn\" "
        "(baseline_majority) still gets about 73% accuracy, so compare models on recall, "
        "precision and F1 for the churn class.")

# ---------------- one run in detail ----------------
st.sidebar.header("Filters")
label = {r.run_id: f"{r.model_name} (run {r.run_id})" for r in runs.itertuples()}
default = int(runs.loc[runs["f1"].idxmax(), "run_id"])
run_id = st.sidebar.selectbox("Model run", list(label), index=list(label).index(default),
                              format_func=label.get)
contracts = ["All"] + query("SELECT name FROM contract_types ORDER BY contract_type_id")["name"].tolist()
contract = st.sidebar.selectbox("Contract type", contracts)
min_prob = st.sidebar.slider("Minimum churn probability", 0.0, 1.0, 0.5, 0.05)
limit = st.sidebar.number_input("Max rows", 10, 2000, 100, step=10)

run = runs.set_index("run_id").loc[run_id]
st.subheader(f"Run {run_id}: {run.model_name}")
cols = st.columns(5)
for col, m in zip(cols, metric_cols):
    col.metric(m.replace("_", " ").title(), f"{run[m]:.3f}")

cm = query(CONFUSION_SQL, run_id=run_id)
matrix = (cm.pivot(index="actual_churn", columns="predicted_churn", values="customers")
            .reindex(index=[False, True], columns=[False, True]).fillna(0).astype(int))
matrix.index = ["Actual: stays", "Actual: churns"]
matrix.columns = ["Predicted: stays", "Predicted: churns"]
left, right = st.columns([1, 2])
with left:
    st.markdown("**Confusion matrix (computed with SQL GROUP BY)**")
    st.dataframe(matrix, width="stretch")
with right:
    st.markdown("**How to read it:** the bottom-left cell counts churners the model missed "
                "(false negatives). Those are the customers a retention team would lose "
                "without noticing, so for churn, recall matters most.")

st.subheader("Customers most likely to churn")
at_risk = query(AT_RISK_SQL, run_id=run_id, min_prob=min_prob, contract=contract, limit=int(limit))
st.caption(f"{len(at_risk)} customers shown (test set only, sorted by churn probability)")
st.dataframe(
    at_risk, hide_index=True, width="stretch",
    column_config={"churn_probability": st.column_config.ProgressColumn(
        "Churn probability", min_value=0.0, max_value=1.0, format="%.2f")},
)
