-- Calendar dimension. The wide range also covers the stray years TLC files sometimes contain.
with spine as (
    {{ dbt_utils.date_spine(
        datepart   = "day",
        start_date = "cast('2000-01-01' as date)",
        end_date   = "cast('2030-01-01' as date)"
    ) }}
)

select
    to_char(date_day, 'YYYYMMDD')::int          as date_key,
    date_day::date                              as full_date,
    extract(year  from date_day)::int           as year_num,
    extract(month from date_day)::int           as month_num,
    to_char(date_day, 'FMMonth')                as month_name,
    to_char(date_day, 'YYYY-MM')                as year_month,
    extract(isodow from date_day)::int          as iso_day_of_week,
    to_char(date_day, 'FMDay')                  as day_name,
    extract(isodow from date_day) in (6, 7)     as is_weekend
from spine
