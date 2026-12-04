{#
  Schema-drift guard. Returns "<column>::<dtype>" if the column exists in the
  relation, otherwise "null::<dtype>". Lets Silver keep one stable schema while
  Bronze gains columns over time (e.g. cbd_congestion_fee from Jan 2025).
  Bronze column names are already lower-cased by ingestion/bronze.py.
#}
{% macro col_or_null(relation, column, dtype='numeric(12,2)') -%}
    {%- set existing = [] -%}
    {%- if execute -%}
        {%- for c in adapter.get_columns_in_relation(relation) -%}
            {%- do existing.append(c.name | lower) -%}
        {%- endfor -%}
    {%- endif -%}
    {%- if (column | lower) in existing -%}
        {{ column | lower }}::{{ dtype }}
    {%- else -%}
        null::{{ dtype }}
    {%- endif -%}
{%- endmacro %}
