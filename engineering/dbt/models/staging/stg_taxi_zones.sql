{{ config(materialized='view') }}

-- TLC uses 'N/A' placeholders (zones 264, 265): normalise them to 'Unknown'.
select
    location_id::smallint                                               as zone_id,
    case when borough = 'N/A' then 'Unknown' else borough end           as borough,
    case when zone = 'N/A' then 'Unknown' else zone end                 as zone_name,
    case when service_zone = 'N/A' then 'Unknown' else service_zone end as service_zone,
    (zone ilike '%airport%' or location_id in (1, 132, 138))            as is_airport  -- EWR, JFK, LGA
from {{ source('bronze', 'taxi_zone_lookup') }}