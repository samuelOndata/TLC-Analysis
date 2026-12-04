{{ config(
    materialized='incremental',
    unique_key='trip_key',
    incremental_strategy='delete+insert',
    indexes=[
        {'columns': ['pickup_date_key']},
        {'columns': ['pickup_zone_id']},
        {'columns': ['source_month']}
    ]
) }}

{#
  GRAIN: one taxi trip (one Bronze row). Measures are raw and additive;
  averages and rates are defined once in the metric layer, not here.
  Unknown / out-of-range codes are mapped to the "Unknown" dimension members
  so foreign keys always resolve (the raw code stays in Silver).
#}

select
    trip_key,
    bronze_row_id,
    batch_id,
    source_file,
    source_month,

    to_char(pickup_ts,  'YYYYMMDD')::int                               as pickup_date_key,
    to_char(dropoff_ts, 'YYYYMMDD')::int                               as dropoff_date_key,
    (extract(hour from pickup_ts)::int * 100
        + extract(minute from pickup_ts)::int)                         as pickup_time_key,

    case when pickup_zone_id  between 1 and 265 then pickup_zone_id  else 264 end as pickup_zone_id,
    case when dropoff_zone_id between 1 and 265 then dropoff_zone_id else 264 end as dropoff_zone_id,
    case when payment_type_id in (0,1,2,3,4,5,6) then payment_type_id else 5  end as payment_type_id,
    case when rate_code_id in (1,2,3,4,5,6,99)   then rate_code_id    else 99 end as rate_code_id,
    vendor_id,

    passenger_count,
    trip_distance,
    duration_min,
    speed_mph,
    fare_amount,
    extra_amount,
    mta_tax,
    tip_amount,
    tolls_amount,
    improvement_surcharge,
    congestion_surcharge,
    airport_fee,
    cbd_congestion_fee,
    total_amount,

    quality_status,
    (quality_status = 'valid')                                         as is_valid_trip,
    pickup_ts,
    dropoff_ts,
    ingested_at
from {{ ref('int_trips_validated') }}
{% if is_incremental() %}
where ingested_at > (select coalesce(max(ingested_at), '1900-01-01'::timestamptz) from {{ this }})
{% endif %}
