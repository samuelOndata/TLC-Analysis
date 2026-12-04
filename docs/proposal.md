# Project Proposal: NYC Taxi Insight Hub

## Executive summary

NYC Taxi and Limousine Commission (TLC) Yellow Taxi trip records are published as monthly files. This project builds a repeatable warehouse and analytics product that ingests those files, preserves source lineage, applies explicit quality rules, and presents approved measures through six Superset dashboards and a governed conversational assistant.

The project is designed to support operational and strategic exploration of recorded taxi activity. It does not claim to measure all New York mobility, unmet travel demand, rider identity, driver income, or profitability.

## Business problem and users

The analytics team receives large monthly files whose schema and completeness can vary over time. Manual loading and spreadsheet analysis make it difficult to reproduce results, compare periods, detect source changes, or explain why two reports differ. Decision makers need a common definition for each measure and a traceable path from a chart back to the source data.

The intended users are:

- **Operations analysts**, who compare trip activity by pickup hour, weekday, borough, and zone when considering capacity allocation.
- **Commercial analysts**, who inspect TLC-reported amounts, fare components, payment mix, and rate-code segments.
- **Data stewards**, who monitor missing, suspect, invalid, unreconciled, or unapproved records.
- **Managers and reviewers**, who need concise dashboard summaries and reproducible explanations of how a number was calculated.

Questions the product is designed to help answer include:

1. How does valid recorded trip volume vary by hour, weekday, borough, or month?
2. Which recorded pickup/drop-off areas and routes have the most trips or TLC-reported revenue?
3. How do recorded fares, payment types, card tips, and separately reported fee components vary?
4. Which months have quality or reconciliation issues that should limit decision use?
5. What share of valid recorded activity involves an airport zone under the project's zone rule?

## Scope and exclusions

### In scope

- Monthly Yellow Taxi Parquet files and the TLC Taxi Zone Lookup.
- Idempotent ingestion, file checks, schema-drift recording, MinIO raw landing, and PostgreSQL Bronze storage.
- dbt staging, record-level quality flags, a Gold trip star schema, data tests, monthly approval controls, and certified Analytics models.
- A documented semantic metric catalogue used by Superset and the assistant.
- Six decision-oriented Superset dashboards and a versioned import bundle.
- A Next.js chat interface and FastAPI service that validate a request, query approved metrics with read-only parameterized SQL, explain the result, and can prepare an unpublished chart/dashboard draft for review.
- A reproducible Compose setup, evaluation cases, automated checks, and an end-to-end smoke test.

### Out of scope

- Green taxis, rideshare providers, other transportation modes, rider/driver identity, individual earnings, wait times, cancellations, or driver profitability.
- Causal claims about policy changes, congestion, service quality, or unmet need.
- Automatic publication of AI-generated dashboards without human review.
- Emissions estimates until an explicit factor and its source are documented.

## Proposed solution and design decisions

1. **Keep raw data and transformations separate.** MinIO retains the landed source object; Bronze retains source-shaped rows and ingestion metadata. This supports replay and lineage.
2. **Use a medallion warehouse.** Silver casts fields and assigns quality flags while retaining rows for audit. Gold models one row per trip and descriptive dimensions. Analytics publishes certified decision datasets and purpose-built dashboard aggregates.
3. **Separate record checks from period approval.** dbt tests check model properties and business assertions. A monthly quality model separately checks Bronze-to-Gold row reconciliation and the configured valid-trip-rate threshold. Analytics publication is downstream of the dbt test gate; a failed core test must not replace the previously published Analytics snapshot.
4. **Define metrics once.** The metric catalogue specifies formulas, dimensions, time grains, filters, owners, and caveats. Superset charts and assistant queries must follow those definitions. Ratios use additive numerators and denominators; they are not averages of row-level ratios.
5. **Constrain AI authority.** The language model proposes a structured metric request. The API validates it against the catalogue and date/filter rules, compiles parameterized read-only SQL, and returns the computed rows and provenance. The model does not author or execute SQL. Generated charts remain drafts pending explicit review.
6. **Make dashboard setup reproducible.** Superset dashboards, charts, datasets, and connection references are exported as a bundle. Passwords and local data stay outside the export.
7. **Limit parallel warehouse work.** dbt uses one thread by default in this environment to reduce concurrent writes and disk pressure. Higher concurrency should be adopted only after resource checks.

## Success measures

| Measure | Target / acceptance rule | How it is checked |
|---|---|---|
| Source integrity | File is readable Parquet, exceeds the configured minimum size, and has matching header/footer checks; checksum is recorded. | Ingestion logs and `bronze.ingestion_manifest`. |
| Idempotency | Re-ingesting the same month and checksum does not append duplicate rows. | Repeat-ingestion evaluation and manifest evidence. |
| Traceability | A fact row carries batch and source-file lineage back to the ingestion manifest. | dbt model inspection and data dictionary. |
| Transformation quality | Core dbt tests pass before Analytics publication. | Airflow task state and dbt test output. |
| Decision eligibility | A month is approved only when it is non-empty, reconciles to the loaded manifest, and meets the configured valid-trip-rate threshold. | `analytics.dq_monthly_summary`. |
| Metric consistency | The same approved metric and filters return the same values in PostgreSQL/dbt, Superset, and the assistant. | Metric reconciliation record. |
| Dashboard completeness | Six dashboards use approved metric definitions and give a decision-oriented interpretation; each contains KPIs and supporting visuals. | Superset export inspection and final browser review. |
| Assistant safety | Unsupported or malformed requests do not reach the warehouse; supported answers include metric, date/filter interpretation, and source provenance. | Evaluation pack and automated API tests. |
| Reproducibility | A reviewer can configure and start the stack, load the reference data and demonstration months, import dashboards, and run documented checks. | README commands, Compose health, smoke test, and final evidence. |

These are acceptance targets, not a claim that every operational target has been measured in every environment. The evaluation pack and evidence checklist distinguish automated results from demonstration evidence that still needs to be captured.

## Risks, controls, and limitations

| Risk | Consequence | Control / disclosure |
|---|---|---|
| TLC source values are missing or implausible. | A chart can be numerically correct but misleading about the underlying trip. | Retain records with `valid`, `suspect`, or `invalid` status; publish quality context and use metric-specific eligibility rules. |
| Source files change schema or checksum. | A new column may not flow into every downstream model, and a changed historical month can require model rebuilds. | Record schema metadata and drift; explicitly handle supported optional fields; review and backfill changed months. |
| A source month is unavailable. | A scheduled refresh cannot complete for that period. | Fail visibly after retries, retain the prior published Analytics snapshot, and rerun when the source is available. |
| A metric is interpreted inconsistently. | Dashboards and chat disagree. | Maintain the catalogue and perform cross-surface reconciliation. |
| The language model omits a filter or proposes an unsupported measure. | The response could answer the wrong question or overstate what the data contains. | Validate structured output, apply deterministic date/filter checks, reject unsupported requests, and show provenance. |
| Dashboard plugins or target versions differ. | A valid export may import but fail to render a chart. | Pin the tested Superset image and perform a browser review after import. |
| Dataset coverage is narrow or geographically uneven. | Recorded trip activity can be mistaken for total need or service quality. | State the Yellow Taxi scope and avoid causal or population-wide claims. |
| Local resource limits constrain processing. | Long dbt runs, checkpoints, or container instability. | Default to one dbt thread, process months sequentially, and monitor disk and Docker/WSL health. |

## Deliverables

The repository contains the source project, dbt models and tests, Airflow DAGs, Compose configuration, source and data documentation, semantic metric catalogue, six-dashboard Superset export, assistant, Q10 evaluation pack, and reproducible test commands. The submission archive must be regenerated after final edits. Screenshots and presentation evidence are intentionally left for the student to add; see [`evidence_checklist.md`](evidence_checklist.md).
