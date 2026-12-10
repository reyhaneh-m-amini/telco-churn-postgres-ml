"""Build customer_documents (JSONB) from the relational tables.   Usage: python -m churn.build_jsonb"""
from sqlalchemy import text

from churn.db import get_engine, run_sql_script


def build() -> None:
    with get_engine().begin() as conn:
        run_sql_script(conn, "03_jsonb.sql")
    with get_engine().connect() as conn:
        n = conn.execute(text("SELECT count(*) FROM customer_documents")).scalar_one()
        sample = conn.execute(text("SELECT jsonb_pretty(doc) FROM customer_documents "
                                   "ORDER BY customer_id LIMIT 1")).scalar_one()
    print(f"customer_documents: {n} JSONB documents. Example:\n{sample}")


if __name__ == "__main__":
    build()
