-- Role-playing view over dim_zone for the drop-off side of a trip.
select
    zone_id      as dropoff_zone_id,
    borough      as dropoff_borough,
    zone_name    as dropoff_zone_name,
    service_zone as dropoff_service_zone,
    is_airport   as dropoff_is_airport
from {{ ref('dim_zone') }}
