## Relational vs JSONB benchmark (100 timed runs per query after 5 warm-up runs)

server = mean execution time from pg_stat_statements; client = median end-to-end time in Python (execute + fetch all rows).

| query   | task                                                  | design        |   rows |   server_mean_ms |   server_std_ms |   client_median_ms |   client_p95_ms |   server_vs_relational |
|:--------|:------------------------------------------------------|:--------------|-------:|-----------------:|----------------:|-------------------:|----------------:|-----------------------:|
| q1      | Full feature table, all 7043 rows (ML training input) | jsonb         |   7043 |           44.436 |           8.078 |             51.048 |          70.047 |                   1.08 |
| q1      | Full feature table, all 7043 rows (ML training input) | relational    |   7043 |           41.129 |           6.663 |             55.073 |          61.267 |                   1    |
| q2      | Point lookup of one customer                          | jsonb         |      1 |            0.013 |           0.003 |              0.131 |           0.166 |                   0.59 |
| q2      | Point lookup of one customer                          | jsonb_noindex |      1 |            1.68  |           0.143 |              2.19  |           2.537 |                  76.36 |
| q2      | Point lookup of one customer                          | relational    |      1 |            0.022 |           0.011 |              0.11  |           0.553 |                   1    |
| q3      | Aggregate: churn rate per contract                    | jsonb         |      3 |            4.504 |           0.879 |              5.316 |           6.021 |                   0.93 |
| q3      | Aggregate: churn rate per contract                    | relational    |      3 |            4.827 |           0.963 |              4.725 |           6.958 |                   1    |
| q4      | Selective filter on 4 attributes                      | jsonb         |   1138 |            4.726 |           0.488 |              5.78  |           6.415 |                   0.57 |
| q4      | Selective filter on 4 attributes                      | relational    |   1138 |            8.293 |           0.414 |              9.359 |          10.266 |                   1    |

`server_vs_relational` = JSONB server time / relational server time (below 1 means JSONB was faster).

## Storage

| design                     |   table_bytes |   index_bytes |   total_bytes |   total_kb |
|:---------------------------|--------------:|--------------:|--------------:|-----------:|
| relational (5 tables)      |   1.46637e+06 |   1.18784e+06 |   2.65421e+06 |       2592 |
| jsonb (customer_documents) |   4.79232e+06 |   1.54829e+06 |   6.34061e+06 |       6192 |
