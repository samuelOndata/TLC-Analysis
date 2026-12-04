{{ config(materialized='view') }}

{#
  STAGING = rename + cast, nothing else. No filtering, no business rules,
  so row count here must equal bronze.yellow_trips exactly.
#}
{% set bronze = source('bronze', 'yellow_trips') %}

select
    -- lineage / technical columns
    technical_row_id                          as bronze_row_id,
    batch_id,
    source_file,
    source_month,
    ingested_at,

    -- business columns, explicit types
    vendorid::smallint                        as vendor_id,
    tpep_pickup_datetime::timestamp           as pickup_ts,
    tpep_dropoff_datetime::timestamp          as dropoff_ts,
    passenger_count::smallint                 as passenger_count,
    trip_distance::numeric(12,2)              as trip_distance,
    ratecodeid::smallint                      as rate_code_id,
    store_and_fwd_flag,
    pulocationid::smallint                    as pickup_zone_id,
    dolocationid::smallint                    as dropoff_zone_id,
    payment_type::smallint                    as payment_type_id,

    fare_amount::numeric(12,2)                as fare_amount,
    extra::numeric(12,2)                      as extra_amount,
    mta_tax::numeric(12,2)                    as mta_tax,
    tip_amount::numeric(12,2)                 as tip_amount,
    tolls_amount::numeric(12,2)               as tolls_amount,
    improvement_surcharge::numeric(12,2)      as improvement_surcharge,
    congestion_surcharge::numeric(12,2)       as congestion_surcharge,
    {{ col_or_null(bronze, 'airport_fee') }}        as airport_fee,
    {{ col_or_null(bronze, 'cbd_congestion_fee') }} as cbd_congestion_fee,
    total_amount::numeric(12,2)               as total_amount
from {{ bronze }}
