{{ config(materialized='table') }}

-- One row per source month, reporting period, and pickup borough.
-- The quality fields are monthly controls: they repeat for each period/borough
-- and must be read with MAX (never summed).
with period_rows as (
    select
        c.*,
        p.period_grain,
        p.period_start
    from {{ ref('certified_trips') }} c
    cross join lateral (values
        ('week'::text, c.pickup_week::date),
        ('month'::text, date_trunc('month', c.pickup_date)::date)
    ) as p(period_grain, period_start)
)

select
    p.source_month,
    p.period_grain,
    p.period_start,
    coalesce(p.pickup_borough, 'Unknown') as pickup_borough,
    count(*) as source_trip_rows,
    sum(p.metric_trips)::bigint as valid_trips,
    round(sum(p.metric_trips)::numeric / nullif(count(*), 0), 4) as valid_trip_rate,
    sum(p.metric_total_revenue) as total_revenue_usd,
    sum(p.metric_average_fare) as fare_amount_sum_usd,
    count(p.metric_average_fare) as fare_amount_trip_count,
    sum(p.metric_average_distance) as distance_miles_sum,
    count(p.metric_average_distance) as distance_trip_count,
    sum(p.metric_average_duration) as duration_minutes_sum,
    count(p.metric_average_duration) as duration_trip_count,
    sum(case when p.is_valid_trip then coalesce(p.extra_amount, 0) else 0 end) as extra_amount_sum_usd,
    sum(case when p.is_valid_trip then coalesce(p.tolls_amount, 0) else 0 end) as tolls_amount_sum_usd,
    sum(p.metric_congestion_fee_revenue) as congestion_fee_sum_usd,
    max(p.ingested_at) as last_trip_ingested_at,
    max(q.bronze_rows) as bronze_rows_month,
    max(q.fct_rows) as fact_rows_month,
    max(q.rows_match::int)::boolean as monthly_rows_match,
    max(q.approved_for_decisions::int)::boolean as approved_for_decisions,
    max(q.loaded_batch_count) as loaded_batch_count,
    max(q.failed_batch_count) as failed_batch_count,
    max(q.loaded_schema_versions) as loaded_schema_versions,
    max(q.last_ingested_at) as last_manifest_ingested_at
from period_rows p
left join {{ ref('dq_monthly_summary') }} q using (source_month)
group by 1, 2, 3, 4
