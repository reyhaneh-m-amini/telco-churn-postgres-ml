## Exploratory analysis (SQL)

### churn by contract

| contract       |   customers |   churned |   churn_rate_pct |
|:---------------|------------:|----------:|-----------------:|
| Month-to-month |        3875 |      1655 |             42.7 |
| One year       |        1473 |       166 |             11.3 |
| Two year       |        1695 |        48 |              2.8 |

### churn by internet

| internet_service   |   customers |   churn_rate_pct |   avg_monthly_charges |
|:-------------------|------------:|-----------------:|----------------------:|
| Fiber optic        |        3096 |             41.9 |                 91.5  |
| DSL                |        2421 |             19   |                 58.1  |
| No                 |        1526 |              7.4 |                 21.08 |

### churn by tenure

| tenure_bucket   |   customers |   churn_rate_pct |
|:----------------|------------:|-----------------:|
| 0-1 yr          |        2069 |             48.3 |
| 1-2 yrs         |        1047 |             29.5 |
| 2-4 yrs         |        1624 |             20.9 |
| 4+ yrs          |        2303 |              9.6 |
