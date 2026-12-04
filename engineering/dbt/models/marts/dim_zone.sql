-- One physical zone dimension (TLC ids 1-265, incl. 264 Unknown / 265 Outside NYC).
select
    zone_id,
    borough,
    zone_name,
    service_zone,
    is_airport
from {{ ref('stg_taxi_zones') }}
