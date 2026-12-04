-- One row per minute of the day (1,440 rows). time_key = HHMM as an integer.
select
    h * 100 + m   as time_key,
    h             as hour_24,
    m             as minute_num,
    case
        when h between 7  and 9  then 'Morning peak'
        when h between 16 and 19 then 'Evening peak'
        when h >= 22 or h < 5    then 'Late night'
        else 'Off-peak'
    end           as service_period
from generate_series(0, 23) as h,
     generate_series(0, 59) as m
