"""Create all tables by running sql/01_schema.sql.   Usage: python -m churn.setup_db

The SQL is idempotent (CREATE ... IF NOT EXISTS), so running it twice is harmless.
"""
from churn.db import get_engine, read_sql_file


def create_schema() -> None:
    with get_engine().begin() as conn:            # begin() = one transaction, auto-commit at the end
        conn.exec_driver_sql(read_sql_file("01_schema.sql"))


if __name__ == "__main__":
    create_schema()
    print("Schema created.")
