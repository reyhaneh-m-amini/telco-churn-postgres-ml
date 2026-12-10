"""Database connection helpers shared by every script and the Streamlit app.

Credentials come from the .env file (never hard-coded), so the same code works
on any machine that has its own .env.
"""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import Connection, Engine, create_engine, text

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = PROJECT_ROOT / "sql"

load_dotenv(PROJECT_ROOT / ".env")


def database_url() -> str:
    """Build a SQLAlchemy URL. 'postgresql+psycopg' = PostgreSQL via the psycopg 3 driver."""
    return (
        "postgresql+psycopg://"
        f"{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}"
        f"@{os.getenv('POSTGRES_HOST', 'localhost')}:{os.getenv('POSTGRES_PORT', '5432')}"
        f"/{os.environ['POSTGRES_DB']}"
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """One Engine (connection pool) per process."""
    return create_engine(database_url(), pool_pre_ping=True)


def read_sql_file(relative_path: str) -> str:
    """Load a .sql file from the sql/ folder, so queries live in SQL files, not Python strings."""
    return (SQL_DIR / relative_path).read_text(encoding="utf-8")


def run_sql_script(conn: Connection, relative_path: str) -> None:
    """Execute a whole .sql file (many statements) inside the caller's transaction.

    It goes straight to the psycopg driver WITHOUT parameters, so '%' characters
    (e.g. in LIKE '%x%') are not mistaken for parameter placeholders.
    """
    conn.connection.driver_connection.execute(read_sql_file(relative_path))


if __name__ == "__main__":
    # Quick connectivity test:  python -m churn.db
    with get_engine().connect() as conn:
        print(conn.execute(text("SELECT current_user, current_database(), version()")).one())
