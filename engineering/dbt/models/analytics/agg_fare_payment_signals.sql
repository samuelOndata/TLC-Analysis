{{ config(materialized='table') }}

-- Fare bands are descriptive dashboard buckets, not official TLC fare classes.
select
    date_trunc('month', c.pickup_date)::date as pickup_month,
    c.pickup_hour,
    coalesce(c.pickup_borough, 'Unknown') as pickup_borough,
    coalesce(c.payment_type, 'Unknown') as payment_type,
    coalesce(c.rate_code, 'Unknown') as rate_code,
    c.pickup_is_weekend,
    case
        when c.fare_amount is null then 'Unreported'
        when c.fare_amount < 10 then 'Under $10'
        when c.fare_amount < 25 then '$10 to under $25'
        when c.fare_amount < 50 then '$25 to under $50'
        else '$50 or more'
    end as fare_band,
    case
        when c.trip_distance is null then 'Unreported'
        when c.trip_distance < 2 then 'Under 2 mi'
        when c.trip_distance < 10 then '2 to under 10 mi'
        else '10 mi or more'
    end as distance_band,
    count(*) as source_trip_rows,
    sum(c.metric_trips)::bigint as valid_trips,
    sum(case when c.is_valid_trip then c.fare_amount end) as fare_amount_sum_usd,
    sum(case when c.is_valid_trip then c.extra_amount end) as extra_amount_sum_usd,
    sum(case when c.is_valid_trip then c.mta_tax end) as mta_tax_sum_usd,
    sum(case when c.is_valid_trip then c.tip_amount end) as tip_amount_sum_usd,
    sum(case when c.is_valid_trip then c.tolls_amount end) as tolls_amount_sum_usd,
    sum(case when c.is_valid_trip then c.improvement_surcharge end) as improvement_surcharge_sum_usd,
    sum(case when c.is_valid_trip then c.airport_fee end) as airport_fee_sum_usd,
    sum(case when c.is_valid_trip then c.congestion_surcharge end) as congestion_surcharge_sum_usd,
    sum(case when c.is_valid_trip then c.cbd_congestion_fee end) as cbd_congestion_fee_sum_usd,
    sum(c.metric_average_distance) as valid_distance_miles_sum,
    count(c.metric_average_distance) as valid_distance_trip_count,
    sum(c.metric_revenue_per_mile_amount) as revenue_per_mile_numerator_usd,
    sum(c.metric_revenue_per_mile_distance) as revenue_per_mile_denominator_miles,
    sum(c.metric_total_revenue) as total_revenue_usd,
    sum(c.metric_tip_rate_tip_amount) as card_tip_rate_numerator_usd,
    sum(c.metric_tip_rate_fare_amount) as card_tip_rate_denominator_usd,
    count(*) filter (where c.is_valid_trip and c.payment_type = 'Credit card') as valid_card_trips
from {{ ref('certified_trips') }} c
group by 1, 2, 3, 4, 5, 6, 7, 8
