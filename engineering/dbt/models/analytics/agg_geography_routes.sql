{{ config(materialized='table') }}

-- Grain: source month x week/month period x pickup/drop-off zone route.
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
    source_month,
    period_grain,
    period_start,
    coalesce(pickup_borough, 'Unknown') as pickup_borough,
    coalesce(pickup_zone, 'Unknown') as pickup_zone,
    coalesce(dropoff_borough, 'Unknown') as dropoff_borough,
    coalesce(dropoff_zone, 'Unknown') as dropoff_zone,
    coalesce(pickup_is_airport, false) as pickup_is_airport,
    coalesce(dropoff_is_airport, false) as dropoff_is_airport,
    count(*) as source_trip_rows,
    sum(metric_trips)::bigint as valid_trips,
    sum(metric_total_revenue) as total_revenue_usd,
    sum(metric_average_fare) as fare_amount_sum_usd,
    count(metric_average_fare) as fare_trip_count,
    sum(metric_average_distance) as distance_miles_sum,
    count(metric_average_distance) as distance_trip_count,
    sum(metric_average_duration) as duration_minutes_sum,
    count(metric_average_duration) as duration_trip_count,
    sum(metric_revenue_per_mile_amount) as revenue_per_mile_numerator_usd,
    sum(metric_revenue_per_mile_distance) as revenue_per_mile_denominator_miles
from period_rows
group by 1, 2, 3, 4, 5, 6, 7, 8, 9
