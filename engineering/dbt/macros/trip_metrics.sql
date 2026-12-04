{# Single definition of duration and speed, reused by quality flags and metrics. #}
{% macro duration_minutes(start_ts, end_ts) -%}
    (extract(epoch from ({{ end_ts }} - {{ start_ts }})) / 60.0)
{%- endmacro %}

{% macro speed_mph(distance, start_ts, end_ts) -%}
    (case when {{ end_ts }} > {{ start_ts }}
          then {{ distance }} / (extract(epoch from ({{ end_ts }} - {{ start_ts }})) / 3600.0)
     end)
{%- endmacro %}
