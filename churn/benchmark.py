"""Relational (normalized + JOINs) vs JSONB (one document per customer) benchmark.

Usage:  python -m churn.build_jsonb   (once, builds the JSONB table)
        python -m churn.benchmark [--reps 50]

For every query in sql/benchmark/ it runs --reps timed executions (after warm-up) and reports
  * server time: mean execution time recorded by the pg_stat_statements extension
    (pure database work, without EXPLAIN ANALYZE's per-node instrumentation overhead)
  * client time: execute + fetch all rows into Python: what an application waits for. It also checks that each
relational/JSONB pair returns the same answer, saves the query plans, and compares
storage size.
"""
import argparse
import statistics
import time
from pathlib import Path

import pandas as pd

from churn.db import PROJECT_ROOT, SQL_DIR, get_engine

BENCH_DIR = SQL_DIR / "benchmark"
RESULTS = PROJECT_ROOT / "results"
WARMUP = 5

DESCRIPTIONS = {
    "q1": "Full feature table, all 7043 rows (ML training input)",
    "q2": "Point lookup of one customer",
    "q3": "Aggregate: churn rate per contract",
    "q4": "Selective filter on 4 attributes",
}

STORAGE_SQL = """
SELECT 'relational (5 tables)' AS design,
       sum(pg_table_size(t))   AS table_bytes,
       sum(pg_indexes_size(t)) AS index_bytes
FROM unnest(ARRAY['customers','accounts','services','contract_types','payment_methods']::regclass[]) t
UNION ALL
SELECT 'jsonb (customer_documents)',
       pg_table_size('customer_documents'), pg_indexes_size('customer_documents')
"""


def run(cur, sql: str) -> list:
    cur.execute(sql)
    return cur.fetchall()


# After a reset, the statement executed most often is the one being measured.
STATS_SQL = """
SELECT calls, mean_exec_time, stddev_exec_time
FROM pg_stat_statements
WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
  AND query NOT ILIKE '%pg_stat_statements%'
ORDER BY calls DESC
LIMIT 1
"""


def measure(cur, sql: str, reps: int) -> dict:
    for _ in range(WARMUP):                       # warm the cache first
        run(cur, sql)
    run(cur, "SELECT pg_stat_statements_reset()")
    client = []
    for _ in range(reps):
        t0 = time.perf_counter()
        rows = run(cur, sql)
        client.append((time.perf_counter() - t0) * 1000)
    calls, server_mean, server_std = run(cur, STATS_SQL)[0]
    assert calls == reps, f"pg_stat_statements saw {calls} calls, expected {reps}"
    return {"rows": len(rows),
            "server_mean_ms": server_mean,
            "server_std_ms": server_std,
            "client_median_ms": statistics.median(client),
            "client_p95_ms": statistics.quantiles(client, n=20)[-1]}


def main(reps: int) -> None:
    engine = get_engine()
    # VACUUM cannot run inside a transaction, so use an autocommit connection.
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS pg_stat_statements")
        conn.exec_driver_sql("VACUUM ANALYZE")
    plans_dir = RESULTS / "plans"
    plans_dir.mkdir(parents=True, exist_ok=True)

    rows, answers = [], {}
    # Autocommit: each query is its own statement, no long-running transaction.
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        cur = conn.connection.driver_connection.cursor()   # raw psycopg cursor: least overhead
        if run(cur, "SELECT count(*) FROM customer_documents")[0][0] == 0:
            raise SystemExit("customer_documents is empty: run  python -m churn.build_jsonb  first")

        for path in sorted(BENCH_DIR.glob("q*.sql")):
            qid, design = path.stem.split("_", 1)
            sql = path.read_text()
            answers[path.stem] = run(cur, sql)
            m = measure(cur, sql, reps)
            plan = "\n".join(r[0] for r in run(cur, "EXPLAIN (ANALYZE, BUFFERS) " + sql))
            (plans_dir / f"{path.stem}.txt").write_text(plan + "\n")
            rows.append({"query": qid, "task": DESCRIPTIONS[qid], "design": design, **m})
            print(f"{path.stem:<18} rows={m['rows']:<5} server={m['server_mean_ms']:8.3f} ms "
                  f"client={m['client_median_ms']:8.3f} ms")

        storage = pd.read_sql(STORAGE_SQL, conn)

    # Same question -> same answer? (Q2 returns differently shaped rows, so only count rows.)
    for q in ("q1", "q3", "q4"):
        same = answers[f"{q}_relational"] == answers[f"{q}_jsonb"]
        print(f"{q}: relational and JSONB results identical = {same}")
        assert same, f"{q} results differ"
    assert len(answers["q2_relational"]) == len(answers["q2_jsonb"]) == len(answers["q2_jsonb_noindex"]) == 1

    df = pd.DataFrame(rows).round(3)
    rel = df[df.design == "relational"].set_index("query")["server_mean_ms"]
    df["server_vs_relational"] = (df["server_mean_ms"] / df["query"].map(rel)).round(2)
    storage["total_bytes"] = storage.table_bytes + storage.index_bytes
    storage["total_kb"] = (storage.total_bytes / 1024).round(0).astype(int)

    df.to_csv(RESULTS / "benchmark.csv", index=False)
    (RESULTS / "benchmark.md").write_text(
        f"## Relational vs JSONB benchmark ({reps} timed runs per query after {WARMUP} warm-up runs)\n\n"
        "server = mean execution time from pg_stat_statements; client = median end-to-end "
        "time in Python (execute + fetch all rows).\n\n"
        + df.to_markdown(index=False)
        + "\n\n`server_vs_relational` = JSONB server time / relational server time "
          "(below 1 means JSONB was faster).\n\n## Storage\n\n"
        + storage.to_markdown(index=False) + "\n")
    print("\n" + df.to_string(index=False) + "\n\n" + storage.to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reps", type=int, default=50)
    main(parser.parse_args().reps)
