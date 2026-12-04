{#
  By default dbt builds "<target_schema>_<custom_schema>" (e.g. silver_gold).
  We want the +schema value used exactly, so models land in
  silver / gold / analytics as designed in infra/init-scripts.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
