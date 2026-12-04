{{ config(materialized='table') }}

-- Grain: pickup day/month/hour x borough/zone route x airport/geography segment.
-- Emissions remain NULL until a documented kg-per-mile factor is configured.
select
    c.pickup_month,
    c.pickup_date,
    c.pickup_day_of_week,
    c.pickup_hour,
    coalesce(c.pickup_borough, 'Unknown') as pickup_borough,
    coalesce(c.pickup_zone, 'Unknown') as pickup_zone,
    coalesce(c.dropoff_borough, 'Unknown') as dropoff_borough,
    coalesce(c.dropoff_zone, 'Unknown') as dropoff_zone,
    coalesce(c.pickup_is_airport, false) as pickup_is_airport,
    coalesce(c.dropoff_is_airport, false) as dropoff_is_airport,
    case
        when c.is_airport_trip then 'Airport connection'
        when c.pickup_borough = 'Manhattan' then 'Manhattan core'
        when c.pickup_borough is null then 'Unknown geography'
        else 'Outer borough'
    end as geography_segment,
    count(*) as source_trip_rows,
    sum(c.metric_trips)::bigint as valid_trips,
    sum(c.metric_airport_trip)::bigint as valid_airport_trips,
    sum(c.metric_total_revenue) as total_revenue_usd,
    sum(c.metric_average_distance) as valid_distance_miles_sum,
    count(c.metric_average_distance) as valid_distance_trip_count,
    sum(c.metric_average_duration) as valid_duration_minutes_sum,
    count(c.metric_average_duration) as valid_duration_trip_count,
    sum(c.metric_total_revenue) / nullif(sum(c.metric_trips), 0) as revenue_per_valid_trip_usd,
    sum(c.metric_airport_trip)::numeric / nullif(sum(c.metric_trips), 0) as airport_trip_share,
    {% if var('emissions_kg_per_mile', none) is not none %}
    sum(c.metric_average_distance) * {{ var('emissions_kg_per_mile') }}::numeric
    {% else %}
    null::numeric
    {% endif %} as estimated_emissions_kg
from {{ ref('certified_trips') }} c
group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11
