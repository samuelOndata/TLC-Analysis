{{ config(materialized='table') }}

-- {#
--   Certified, row-level dataset for decision dashboards.
--   Airflow runs this analytics-tagged model only after dbt tests pass. Keeping it
--   materialized preserves the last published snapshot if an upstream test fails.
--   All trip statuses from approved months are retained so the valid-trip-rate
--   denominator remains complete; metric helper columns apply each metric's own
--   eligibility rules without a dataset-wide valid-only filter.
-- #}

with approved_months as (
    select source_month
    from {{ ref('dq_monthly_summary') }}
    where approved_for_decisions
),

enriched as (
    select
        f.*,
        d.full_date as pickup_date,
        d.year_month as pickup_month,
        d.day_name as pickup_day_of_week,
        d.is_weekend as pickup_is_weekend,
        date_trunc('week', d.full_date)::date as pickup_week,
        t.hour_24 as pickup_hour,
        t.service_period as pickup_service_period,
        pz.pickup_borough,
        pz.pickup_zone_name as pickup_zone,
        pz.pickup_is_airport,
        dz.dropoff_borough,
        dz.dropoff_zone_name as dropoff_zone,
        dz.dropoff_is_airport,
        pay.payment_type_name as payment_type,
        rate.rate_code_name as rate_code
    from {{ ref('fct_trip') }} f
    join approved_months a using (source_month)
    left join {{ ref('dim_date') }} d
        on f.pickup_date_key = d.date_key
    left join {{ ref('dim_time') }} t
        on f.pickup_time_key = t.time_key
    left join {{ ref('dim_pickup_zone') }} pz
        on f.pickup_zone_id = pz.pickup_zone_id
    left join {{ ref('dim_dropoff_zone') }} dz
        on f.dropoff_zone_id = dz.dropoff_zone_id
    left join {{ ref('dim_payment_type') }} pay
        on f.payment_type_id = pay.payment_type_id
    left join {{ ref('dim_rate_code') }} rate
        on f.rate_code_id = rate.rate_code_id
)

select
    trip_key,
    bronze_row_id,
    batch_id,
    source_file,
    source_month,
    pickup_date,
    pickup_week,
    pickup_month,
    pickup_day_of_week,
    pickup_is_weekend,
    pickup_hour,
    pickup_service_period,
    pickup_borough,
    pickup_zone,
    pickup_is_airport,
    dropoff_borough,
    dropoff_zone,
    dropoff_is_airport,
    (pickup_is_airport or dropoff_is_airport) as is_airport_trip,
    payment_type,
    rate_code,
    vendor_id,
    pickup_ts,
    date_trunc('hour', pickup_ts) as pickup_hour_start,
    dropoff_ts,
    ingested_at,
    quality_status,
    is_valid_trip,

    trip_distance,
    duration_min,
    fare_amount,
    extra_amount,
    mta_tax,
    tip_amount,
    tolls_amount,
    improvement_surcharge,
    airport_fee,
    total_amount,
    congestion_surcharge,
    cbd_congestion_fee,

    case when is_valid_trip then 1 else 0 end as metric_trips,
    case when is_valid_trip and total_amount is not null
        then total_amount end as metric_total_revenue,
    case when is_valid_trip and fare_amount is not null
        then fare_amount end as metric_average_fare,
    case when is_valid_trip and payment_type_id = 1 and tip_amount is not null
        then tip_amount end as metric_average_tip,
    case when is_valid_trip and payment_type_id = 1
              and tip_amount is not null and fare_amount > 0
        then tip_amount end as metric_tip_rate_tip_amount,
    case when is_valid_trip and payment_type_id = 1
              and tip_amount is not null and fare_amount > 0
        then fare_amount end as metric_tip_rate_fare_amount,
    case when is_valid_trip and trip_distance > 0
        then trip_distance end as metric_average_distance,
    case when is_valid_trip and duration_min > 0
        then duration_min end as metric_average_duration,
    case when is_valid_trip and total_amount is not null and trip_distance > 0
        then total_amount end as metric_revenue_per_mile_amount,
    case when is_valid_trip and total_amount is not null and trip_distance > 0
        then trip_distance end as metric_revenue_per_mile_distance,
    case when is_valid_trip and pickup_ts is not null
        then 1 else 0 end as metric_active_hour_trip,
    case when is_valid_trip and (pickup_is_airport or dropoff_is_airport)
        then 1 else 0 end as metric_airport_trip,
    case when is_valid_trip
        then coalesce(congestion_surcharge, 0) + coalesce(cbd_congestion_fee, 0)
        else 0 end as metric_congestion_fee_revenue
from enriched
