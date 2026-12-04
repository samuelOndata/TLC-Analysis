{{ config(severity='error') }}

-- Business assertion: every loaded source-month row is retained through Silver and Gold.
-- The ingestion manifest is the Bronze row-count control total. Returning any month with
-- different counts signals a dropped or duplicated row in the medallion pipeline.
with bronze_monthly as (
    select
        to_char(make_date("year", "month", 1), 'YYYY-MM') as source_month,
        sum(row_count)::bigint                              as bronze_rows
    from {{ source('bronze', 'ingestion_manifest') }}
    where status = 'loaded'
    group by 1
),

silver_monthly as (
    select source_month, count(*)::bigint as silver_rows
    from {{ ref('int_trips_validated') }}
    group by source_month
),

gold_monthly as (
    select source_month, count(*)::bigint as gold_rows
    from {{ ref('fct_trip') }}
    group by source_month
),

all_months as (
    select source_month from bronze_monthly
    union
    select source_month from silver_monthly
    union
    select source_month from gold_monthly
),

reconciliation as (
    select
        m.source_month,
        coalesce(b.bronze_rows, 0) as bronze_rows,
        coalesce(s.silver_rows, 0) as silver_rows,
        coalesce(g.gold_rows, 0)   as gold_rows
    from all_months m
    left join bronze_monthly b using (source_month)
    left join silver_monthly s using (source_month)
    left join gold_monthly g using (source_month)
)

select *
from reconciliation
where bronze_rows <> silver_rows
   or silver_rows <> gold_rows
