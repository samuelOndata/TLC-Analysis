-- Role-playing view over dim_zone for the pickup side of a trip.
select
    zone_id      as pickup_zone_id,
    borough      as pickup_borough,
    zone_name    as pickup_zone_name,
    service_zone as pickup_service_zone,
    is_airport   as pickup_is_airport
from {{ ref('dim_zone') }}
