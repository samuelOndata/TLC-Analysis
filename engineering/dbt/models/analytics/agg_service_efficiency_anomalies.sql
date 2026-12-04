{{ config(materialized='table') }}

-- Reads all Silver/Gold rows, including unapproved months, for quality monitoring.
with trip_rows as (
    select
        f.source_month,
        f.trip_key,
        f.vendor_id,
        coalesce(pz.pickup_borough, 'Unknown') as pickup_borough,
        coalesce(pz.pickup_zone_name, 'Unknown') as pickup_zone,
        coalesce(dz.dropoff_zone_name, 'Unknown') as dropoff_zone,
        coalesce(pay.payment_type_name, 'Unknown') as payment_type,
        coalesce(rate.rate_code_name, 'Unknown') as rate_code,
        f.pickup_ts,
        f.trip_distance,
        f.duration_min,
        f.speed_mph,
        f.fare_amount,
        f.total_amount,
        f.quality_status,
        i.is_duplicate,
        i.flag_implausible_speed,
        i.flag_negative_amount,
        i.flag_null_zone,
        i.flag_pickup_after_dropoff,
        i.flag_unrealistic_duration,
        i.flag_zero_distance,
        i.flag_unknown_payment,
        i.flag_missing_rate_code,
        i.flag_unknown_rate,
        i.flag_unsupported_rate_code,
        i.flag_out_of_period
    from {{ ref('fct_trip') }} f
    join {{ ref('int_trips_validated') }} i
        on f.bronze_row_id = i.bronze_row_id
    left join {{ ref('dim_pickup_zone') }} pz
        on f.pickup_zone_id = pz.pickup_zone_id
    left join {{ ref('dim_dropoff_zone') }} dz
        on f.dropoff_zone_id = dz.dropoff_zone_id
    left join {{ ref('dim_payment_type') }} pay
        on f.payment_type_id = pay.payment_type_id
    left join {{ ref('dim_rate_code') }} rate
        on f.rate_code_id = rate.rate_code_id
),

monthly_route as (
    select
        source_month,
        vendor_id,
        pickup_borough,
        pickup_zone,
        dropoff_zone,
        payment_type,
        rate_code,
        extract(hour from pickup_ts)::int as pickup_hour,
        count(*) as source_trip_rows,
        count(*) filter (where quality_status = 'valid') as valid_trips,
        count(*) filter (where quality_status = 'suspect') as suspect_trips,
        count(*) filter (where quality_status = 'invalid') as invalid_trips,
        count(*) filter (where is_duplicate) as duplicate_rows,
        count(*) filter (where flag_implausible_speed) as implausible_speed_rows,
        count(*) filter (where flag_negative_amount) as negative_amount_rows,
        count(*) filter (where flag_null_zone) as missing_zone_rows,
        count(*) filter (where flag_pickup_after_dropoff) as pickup_after_dropoff_rows,
        count(*) filter (where flag_unrealistic_duration) as unrealistic_duration_rows,
        count(*) filter (where flag_zero_distance) as zero_distance_rows,
        count(*) filter (where flag_unknown_payment) as unknown_payment_rows,
        count(*) filter (where flag_missing_rate_code) as missing_rate_code_rows,
        count(*) filter (where flag_unknown_rate) as unknown_rate_rows,
        count(*) filter (where flag_unsupported_rate_code) as unsupported_rate_code_rows,
        count(*) filter (where flag_out_of_period) as out_of_period_rows,
        avg(duration_min) filter (where duration_min > 0) as avg_duration_minutes,
        avg(speed_mph) filter (where speed_mph > 0) as avg_speed_mph,
        avg(trip_distance) filter (where trip_distance > 0) as avg_distance_miles,
        avg(fare_amount) filter (where fare_amount is not null) as avg_fare_usd,
        sum(total_amount) filter (where quality_status = 'valid') as valid_total_amount_usd
    from trip_rows
    group by 1, 2, 3, 4, 5, 6, 7, 8
)

select
    *,
    avg(avg_duration_minutes) over (
        partition by vendor_id, pickup_borough, pickup_zone, dropoff_zone, payment_type, rate_code, pickup_hour
        order by source_month
        rows between 3 preceding and 1 preceding
    ) as prior_three_observed_months_avg_duration_min,
    avg_duration_minutes - avg(avg_duration_minutes) over (
        partition by vendor_id, pickup_borough, pickup_zone, dropoff_zone, payment_type, rate_code, pickup_hour
        order by source_month
        rows between 3 preceding and 1 preceding
    ) as duration_gap_vs_prior_months_min
from monthly_route
