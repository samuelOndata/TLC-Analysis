# Cross-surface metric reconciliation — October 2024

Observed live on 2026-12-04 against the running warehouse. The same approved monthly metric was queried through the dbt-built aggregate in PostgreSQL, Superset SQL Lab, and the AI API. Values match to the cent for every borough.

## Run metadata

| Field | Value |
|---|---|
| Metric | `total_revenue` — Total Revenue (TLC reported) |
| Definition | Sum of TLC `total_amount` for metric-eligible valid trips; USD. It does not add separately reported fees. Cash tips are not included by the source. |
| Grouping | Pickup borough |
| Period | `period_grain = 'month'`, `period_start >= 2024-10-01`, `< 2024-11-01` |
| Eligibility | `approved_for_decisions IS TRUE`; certified valid-trip metric helper |
| Aggregate | `analytics.agg_executive_pulse`, materialized by dbt |
| Model / API | Ollama `qwen3:1.7b`; API provenance reports approved monthly aggregate |
| Superset | Database “NYC Taxi Warehouse (Analytics)”, SQL Lab query ID 1, status `success` |

## Screenshot evidence

- PostgreSQL / `psql`: [`evidence/22_reconciliation_postgres_psql.png`](evidence/22_reconciliation_postgres_psql.png)
- Superset SQL Lab: [`evidence/23_reconciliation_superset_sql_lab.png`](evidence/23_reconciliation_superset_sql_lab.png)
- Assistant answer and chart: [`evidence/16_assistant_grounded_answer_chart_draft.png`](evidence/16_assistant_grounded_answer_chart_draft.png)

## Results by pickup borough

| Pickup borough | dbt/PostgreSQL (USD) | Superset SQL Lab (USD) | AI response (USD) | Difference |
|---|---:|---:|---:|---:|
| Manhattan | 79,793,692.32 | 79,793,692.32 | 79,793,692.32 | 0.00 |
| Queens | 25,711,268.34 | 25,711,268.34 | 25,711,268.34 | 0.00 |
| Brooklyn | 1,784,543.73 | 1,784,543.73 | 1,784,543.73 | 0.00 |
| Bronx | 413,376.61 | 413,376.61 | 413,376.61 | 0.00 |
| Unknown | 376,553.44 | 376,553.44 | 376,553.44 | 0.00 |
| EWR | 10,618.80 | 10,618.80 | 10,618.80 | 0.00 |
| Staten Island | 8,117.75 | 8,117.75 | 8,117.75 | 0.00 |

**Outcome: PASS.** All three surfaces used the same approved month, pickup geography, source table and revenue definition. The AI returned `current_period` 2024-10-01 to 2024-10-31 and source `analytics.agg_executive_pulse`. The live check also found and led to a fix for the planner's omitted explicit month; see [Q10 evaluation](../tests/evaluation_pack.md) and [prompt comparison](prompt_variants.md).

## Reproduction queries

The query was run against the dbt-built monthly aggregate in PostgreSQL and repeated through Superset SQL Lab on the Analytics database connection:

```sql
select
    pickup_borough,
    round(sum(total_revenue_usd)::numeric, 2) as total_revenue
from analytics.agg_executive_pulse
where period_grain = 'month'
  and approved_for_decisions is true
  and period_start >= date '2024-10-01'
  and period_start < date '2024-11-01'
group by pickup_borough
order by total_revenue desc;
```

AI request:

```text
What is TLC-reported revenue by pickup borough for October 2024?
```

The API plan contained `total_revenue`, `pickup_borough`, `start_date=2024-10-01`, `end_date=2024-10-31`; provenance named `analytics.agg_executive_pulse` and `approved_months_only=true`.

This is a live SQL Lab result on the registered Superset warehouse connection rather than a screenshot of a rendered KPI card. Capture a dashboard chart screenshot too if the examiner requires visual evidence specifically.
