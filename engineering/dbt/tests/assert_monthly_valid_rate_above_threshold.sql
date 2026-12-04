-- Business assertion: every loaded month must reach the agreed valid-trip rate.
-- A failing month means "data quality below threshold: pause decisions on that month".
select
    source_month,
    count(*) filter (where is_valid_trip)::numeric / count(*) as valid_rate
from {{ ref('fct_trip') }}
group by source_month
having count(*) filter (where is_valid_trip)::numeric / count(*) < {{ var('min_valid_rate') }}
