# Architecture and pipeline

## 1. Data flow

The implementation is organised around the following path:

```text
NYC TLC monthly Yellow Taxi Parquet ─┐
                                     ├─> MinIO landing ─> bronze PostgreSQL
TLC Taxi Zone Lookup CSV ────────────┘                         │
                                                              v
                                                dbt staging (silver views)
                                                              │
                                                              v
                                           dbt validation (silver table)
                                                              │
                                                              v
                                  dbt dimensions and trip fact (gold tables)
                                                              │
                                                              v
                                          analytics models (analytics schema)
```

Bronze holds source-aligned values and ingestion metadata. Staging casts and renames fields. The intermediate model retains rows and adds quality flags. Gold contains the trip fact and dimensions. The `analytics` schema contains the certified trip dataset, data-quality summary, and six dashboard aggregates. Superset and the AI API consume only this governed schema.

## 2. Components

- **Object storage:** MinIO stores raw monthly Parquet files and the raw zone lookup CSV.
- **Warehouse:** PostgreSQL contains separate `bronze`, `silver`, `gold`, and `analytics` schemas. Airflow metadata uses a separate logical database on the PostgreSQL instance.
- **Ingestion:** Python code in `ingestion/` checks, downloads, validates, lands, and loads source data.
- **Transformations:** dbt Core with the Postgres adapter is in `engineering/dbt/`.
- **Orchestration:** Airflow DAGs are in `orchestration/airflow/dags/`.
- **BI and AI:** Superset provides the six dashboards. A containerized FastAPI API executes allowlisted metric queries, while a containerized Next.js UI handles chat, result previews, and explicit publish confirmation. Ollama runs on the host by default to avoid storing model weights in Docker.

## 3. Airflow workflows

- `nyc_taxi_reference_data` is manually triggered to load the zone lookup and build/test its dbt models.
- `nyc_taxi_backfill` is a manually triggered six-month backfill for October 2024 through March 2025. Its DAG limits active tasks to one.
- `nyc_taxi_pipeline` is scheduled for 06:00 UTC on the fifth day of each month, with `catchup=False` and one active run at a time. It resolves the previous month unless year and month parameters are provided.

The monthly DAG compares the result of monthly taxi ingestion with the zone-lookup result before starting dbt. If either source changed (`ingested` for the month or `loaded` for zones), it runs core dbt models outside Analytics, checks source freshness and the 59 core tests, then publishes the Analytics-tagged models and generates documentation. If both inputs are unchanged (`skipped`), the DAG skips all dbt work and records that decision in its summary. The backfill DAG now follows the same safe-rerun principle: it runs dbt only if at least one of its six monthly inputs was newly ingested or reports drift; when all six are unchanged, it skips the dbt chain. If any backfill month fails, dbt is skipped and the summary task marks the run failed. Documentation generation writes artifacts to the dbt `target/` directory; it is downstream of publication and is not a substitute for the quality gate. The data-quality view marks a month approved only when its fact count reconciles to the loaded manifest and its valid-trip rate meets the configured threshold. Superset is intended to read the Analytics schema only. This monthly approval flag is separate from dbt test status. The dbt build, test, and Analytics publication tasks have zero configured Airflow retries to avoid repeating large warehouse writes. A hard container/host interruption can still leave a task orphaned; after a scheduler restart, Airflow may reset and execute that task attempt again. Inspect task logs and state before manually clearing or launching another dbt command. The precise behavior of unavailable data and partial failures is described in the [source contract](source_contract.md).

## 4. dbt model flow

```text
bronze.yellow_trips ─> stg_yellow_trips ─> int_trips_validated ─> fct_trip
bronze.taxi_zone_lookup ─> stg_taxi_zones ─> dim_zone ─> pickup/dropoff role views
                                                        ├─> dim_payment_type
                                                        ├─> dim_rate_code
                                                        ├─> dim_date
                                                        └─> dim_time
fct_trip + bronze.ingestion_manifest ─> dq_monthly_summary
dq_monthly_summary (approved months) + Gold fact/dimensions ─> certified_trips table
```

The intermediate trip model retains all input rows and assigns `valid`, `suspect`, or `invalid` status. The fact table carries that status and `is_valid_trip`; approved measures are expected to state which statuses they include. `analytics.certified_trips` is a materialized, row-level Superset dataset containing all statuses for approved months, with metric helper columns implementing the catalogue's per-metric eligibility rules. The monthly DAG refreshes this table only after dbt tests pass, preserving the last published snapshot when a test fails. The data-quality view remains separate and includes unapproved months.

## 5. Operational state

Compose has health checks and persistent volumes for the services it defines. Superset dashboards are available as an importable bundle. AI chart drafting requires a Superset service account and a registered `analytics.certified_trips` dataset; the AI API and UI are implemented in `app/` and `web/`. See the [Superset setup](superset_setup.md), [AI assistant setup](ai_assistant.md), and [limitations and next steps](limitations.md).
