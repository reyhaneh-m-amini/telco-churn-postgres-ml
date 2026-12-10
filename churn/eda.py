"""Exploratory analysis straight from PostgreSQL.   Usage: python -m churn.eda

Runs every sql/queries/eda_*.sql file and writes the results to results/eda.md.
"""
import pandas as pd
from sqlalchemy import text

from churn.db import PROJECT_ROOT, SQL_DIR, get_engine


def main() -> None:
    sections = []
    with get_engine().connect() as conn:
        for path in sorted((SQL_DIR / "queries").glob("eda_*.sql")):
            df = pd.read_sql(text(path.read_text()), conn)
            title = path.stem.removeprefix("eda_").replace("_", " ")
            print(f"\n== {title}\n{df.to_string(index=False)}")
            sections.append(f"### {title}\n\n{df.to_markdown(index=False)}\n")
    (PROJECT_ROOT / "results" / "eda.md").write_text("## Exploratory analysis (SQL)\n\n" + "\n".join(sections))


if __name__ == "__main__":
    main()
