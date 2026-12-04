{{ config(
    materialized='incremental',
    unique_key='trip_key',
    incremental_strategy='delete+insert',
    on_schema_change='append_new_columns',
    indexes=[
        {'columns': ['source_month']},
        {'columns': ['quality_status']}
    ]
) }}

{#
  INTERMEDIATE = business cleaning rules.
  Policy: RETAIN every Bronze row and attach quality flags + a quality_status.
  Approved metrics use quality_status = 'valid' only.
#}

with base as (

    select * from {{ ref('stg_yellow_trips') }}
    {% if is_incremental() %}
    -- only batches loaded since the last run
    where ingested_at > (select coalesce(max(ingested_at), '1900-01-01'::timestamptz) from {{ this }})
    {% endif %}

),

keyed as (

    select
        *,
        -- duplicate rule: same vendor, times, zones, distance and total = same trip
        {{ dbt_utils.generate_surrogate_key([
            'vendor_id', 'pickup_ts', 'dropoff_ts', 'pickup_zone_id',
            'dropoff_zone_id', 'trip_distance', 'total_amount'
        ]) }}                                                         as dup_key,
        {{ duration_minutes('pickup_ts', 'dropoff_ts') }}             as duration_min,
        {{ speed_mph('trip_distance', 'pickup_ts', 'dropoff_ts') }}   as speed_mph
    from base

),

ranked as (

    select
        *,
        row_number() over (
            partition by dup_key
            order by ingested_at, bronze_row_id
        ) as dup_rank
    from keyed

),

flagged as (

    select
        {{ dbt_utils.generate_surrogate_key(['dup_key', 'dup_rank']) }} as trip_key,
        *,
        (dup_rank > 1)                                                   as is_duplicate,

        (pickup_ts is null or dropoff_ts is null)                        as flag_null_timestamp,
        (pickup_zone_id is null or dropoff_zone_id is null)              as flag_null_zone,
        (payment_type_id is null or payment_type_id not in (0,1,2,3,4,5,6))    as flag_unknown_payment,
        (rate_code_id is null)                                             as flag_missing_rate_code,
        -- Unknown rate classification is tracked but does not by itself downgrade the trip.
        (rate_code_id is null or rate_code_id = 99)                        as flag_unknown_rate,
        (rate_code_id is not null and rate_code_id not in (1,2,3,4,5,6,99)) as flag_unsupported_rate_code,
        (coalesce(fare_amount,0) < 0 or coalesce(total_amount,0) < 0
            or coalesce(tip_amount,0) < 0 or coalesce(tolls_amount,0) < 0)     as flag_negative_amount,
        (coalesce(trip_distance,0) <= 0)                                 as flag_zero_distance,
        coalesce(dropoff_ts <= pickup_ts, false)                         as flag_pickup_after_dropoff,
        coalesce(duration_min > {{ var('max_duration_minutes') }}, false) as flag_unrealistic_duration,
        coalesce(speed_mph > {{ var('max_speed_mph') }}, false)          as flag_implausible_speed,
        coalesce(to_char(pickup_ts, 'YYYY-MM') <> source_month, false)   as flag_out_of_period
    from ranked

)

select
    *,
    case
        when is_duplicate
          or flag_null_timestamp
          or flag_pickup_after_dropoff
          or flag_negative_amount
          or flag_null_zone
          or flag_out_of_period                then 'invalid'
        when flag_zero_distance
          or flag_unrealistic_duration
          or flag_implausible_speed
          or flag_unknown_payment
          or flag_unsupported_rate_code        then 'suspect'
        else 'valid'
    end as quality_status
from flagged
