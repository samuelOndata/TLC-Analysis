{#
  Governed view for Superset (Dashboard 5) and the AI assistant.
  Reconciles the manifest (Bronze) to the fact table (Gold) per source month
  and shows the valid / suspect / invalid split.
#}
with fct as (
    select
        source_month,
        count(*)                                        as fct_rows,
        count(*) filter (where quality_status = 'valid')   as valid_rows,
        count(*) filter (where quality_status = 'suspect') as suspect_rows,
        count(*) filter (where quality_status = 'invalid') as invalid_rows
    from {{ ref('fct_trip') }}
    group by 1
),

manifest as (
    select
        to_char(make_date("year", "month", 1), 'YYYY-MM') as source_month,
        sum(row_count) filter (where status = 'loaded')::bigint as bronze_rows,
        count(*) filter (where status = 'loaded')::bigint as loaded_batch_count,
        count(*) filter (where status = 'failed')::bigint as failed_batch_count,
        count(distinct schema_hash) filter (where status = 'loaded')::int as loaded_schema_versions,
        max(ingested_at) as last_ingested_at
    from {{ source('bronze', 'ingestion_manifest') }}
    group by 1
),

quality as (
    select
        coalesce(f.source_month, m.source_month) as source_month,
        coalesce(m.bronze_rows, 0) as bronze_rows,
        coalesce(m.loaded_batch_count, 0) as loaded_batch_count,
        coalesce(m.failed_batch_count, 0) as failed_batch_count,
        coalesce(m.loaded_schema_versions, 0) as loaded_schema_versions,
        m.last_ingested_at,
        coalesce(f.fct_rows, 0) as fct_rows,
        (m.bronze_rows is not null
            and f.fct_rows is not null
            and m.bronze_rows = f.fct_rows) as rows_match,
        coalesce(f.valid_rows, 0) as valid_rows,
        coalesce(f.suspect_rows, 0) as suspect_rows,
        coalesce(f.invalid_rows, 0) as invalid_rows,
        round(f.valid_rows::numeric / nullif(f.fct_rows, 0), 4) as valid_trip_rate,
        coalesce(
            f.fct_rows > 0
            and m.bronze_rows = f.fct_rows
            and f.valid_rows::numeric / nullif(f.fct_rows, 0) >= {{ var('min_valid_rate') }},
            false
        ) as approved_for_decisions
    from fct f
    full outer join manifest m using (source_month)
)

select
    *,
    case
        when fct_rows = 0 then 'no_fact_rows'
        when not rows_match then 'row_count_mismatch_or_missing_manifest'
        when not approved_for_decisions then 'valid_rate_below_threshold'
        else 'approved'
    end as approval_reason,
    now() as refreshed_at
from quality
