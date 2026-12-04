{{ config(materialized='table') }}

-- Grain: pickup date x hour x pickup borough x weekend/airport segment.
-- Public-holiday classification is intentionally omitted until a holiday calendar is added.
select
    c.pickup_date,
    c.pickup_day_of_week,
    c.pickup_is_weekend,
    c.pickup_hour,
    c.pickup_service_period,
    coalesce(c.pickup_borough, 'Unknown') as pickup_borough,
    c.is_airport_trip,
    count(*) as source_trip_rows,
    sum(c.metric_trips)::bigint as valid_trips,
    count(distinct c.pickup_hour_start) filter (where c.metric_trips = 1) as active_pickup_hours,
    sum(c.metric_trips)::numeric
        / nullif(count(distinct c.pickup_hour_start) filter (where c.metric_trips = 1), 0)
        as trips_per_active_pickup_hour,
    sum(c.metric_average_distance) as valid_distance_miles_sum,
    count(c.metric_average_distance) as valid_distance_trip_count,
    sum(c.metric_average_duration) as valid_duration_minutes_sum,
    count(c.metric_average_duration) as valid_duration_trip_count
from {{ ref('certified_trips') }} c
group by 1, 2, 3, 4, 5, 6, 7
