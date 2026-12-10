"""ONE-TIME import of the Kaggle CSV into PostgreSQL.

Usage:  python -m churn.import_csv [path/to/csv] [--force]

This is the ONLY place in the project that reads the CSV. Every other script
reads from PostgreSQL with SQL. If the data is already imported the script
stops, unless you pass --force (which empties the tables and imports again).
"""
import argparse
from pathlib import Path

from sqlalchemy import text

from churn.db import PROJECT_ROOT, get_engine, run_sql_script
from churn.setup_db import create_schema

DEFAULT_CSV = PROJECT_ROOT / "data" / "WA_Fn-UseC_-Telco-Customer-Churn.csv"

# Temporary table: lives only for this session, so it never pollutes the schema.
# Every column is text: we load the raw strings first and convert types in SQL.
STAGING_DDL = """
CREATE TEMP TABLE staging_telco (
    customer_id text, gender text, senior_citizen text, partner text, dependents text,
    tenure text, phone_service text, multiple_lines text, internet_service text,
    online_security text, online_backup text, device_protection text, tech_support text,
    streaming_tv text, streaming_movies text, contract text, paperless_billing text,
    payment_method text, monthly_charges text, total_charges text, churn text
) ON COMMIT DROP
"""

CHECK_QUERY = """
SELECT (SELECT count(*) FROM customers)                        AS customers,
       (SELECT count(*) FROM accounts)                         AS accounts,
       (SELECT count(*) FROM services)                         AS services,
       (SELECT count(*) FROM contract_types)                   AS contract_types,
       (SELECT count(*) FROM payment_methods)                  AS payment_methods,
       (SELECT count(*) FROM accounts WHERE total_charges IS NULL) AS null_total_charges,
       (SELECT round(avg(churn::int), 4) FROM customers)       AS churn_rate
"""


def import_csv(csv_path: Path, force: bool = False) -> None:
    create_schema()
    engine = get_engine()

    with engine.begin() as conn:  # ONE transaction: all or nothing
        existing = conn.execute(text("SELECT count(*) FROM customers")).scalar_one()
        if existing and not force:
            raise SystemExit(f"Already imported ({existing} customers). Use --force to re-import.")
        if existing:
            # CASCADE also empties accounts, services and predictions that reference customers.
            conn.execute(text("TRUNCATE customers, contract_types, payment_methods "
                              "RESTART IDENTITY CASCADE"))

        conn.execute(text(STAGING_DDL))

        # COPY ... FROM STDIN streams the file through the driver (psycopg 3).
        cursor = conn.connection.driver_connection.cursor()
        with open(csv_path, "rb") as f, cursor.copy(
            "COPY staging_telco FROM STDIN WITH (FORMAT csv, HEADER true)"
        ) as copy:
            while chunk := f.read(64 * 1024):
                copy.write(chunk)
        print(f"COPY loaded {cursor.rowcount} raw rows into staging_telco")

        run_sql_script(conn, "02_import_transform.sql")

    with engine.connect() as conn:
        print(dict(conn.execute(text(CHECK_QUERY)).mappings().one()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--force", action="store_true", help="empty the tables and import again")
    args = parser.parse_args()
    import_csv(args.csv, args.force)
