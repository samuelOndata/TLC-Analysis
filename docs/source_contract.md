# Source contract and ingestion

## 1. Inputs

### Yellow Taxi trip data

- Source: NYC TLC monthly Yellow Taxi trip records.
- URL pattern used by ingestion: `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_YYYY-MM.parquet`.
- Format: Parquet, one published file per calendar month. Trip timestamps around month boundaries may not match the source-file month exactly; the dbt quality model flags pickup timestamps outside the declared source month.
- Expected fields include vendor, pickup/drop-off timestamps, passenger count, distance, rate code, pickup/drop-off location IDs, payment type, fare components, and total amount. Exact columns and types may change between source months.
- The pipeline verifies a configurable minimum file size and the Parquet `PAR1` header and footer, then computes a SHA-256 checksum. These checks establish file integrity/type at a basic level; they do not establish that every trip value is accurate.

### Taxi Zone Lookup

- Source URL is configured as `TLC_ZONE_LOOKUP_URL` and defaults to `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv`.
- Required CSV fields: `LocationID`, `Borough`, `Zone`, and `service_zone`.
- The loader rejects a lookup containing fewer than 200 rows, stores the raw CSV in MinIO under a checksum-based key, and replaces the bronze lookup rows transactionally when the checksum changes.

Use and attribution should follow the terms and notices published with the TLC data. The project does not add rider or driver identity data.

## 2. Landing and bronze behavior

Trip files are downloaded to a temporary path, validated, and uploaded to the MinIO raw bucket using:

```text
yellow/year=YYYY/month=MM/yellow_tripdata_YYYY-MM.parquet
```

The bronze loader reads the landed Parquet file, records its schema hash and column list in the ingestion manifest, and adds newly seen columns to `bronze.yellow_trips`. Each bronze row includes `technical_row_id`, `batch_id`, `source_file`, `source_month`, and `ingested_at`. Source fields are lower-cased for the PostgreSQL table.

## 3. Reruns, failures, and schema changes

- **Source unavailable:** the ingestion function returns a skipped result when its availability check fails. In the scheduled Airflow DAG, the separate `check_source` task raises an error for a non-200 response and retries; after retries are exhausted, that DAG run fails. A later scheduled or manual run can try again.
- **Same month and same checksum already loaded:** the manifest returns the existing loaded batch and ingestion skips the duplicate load.
- **Monthly pipeline rerun with unchanged inputs:** after monthly ingestion and the zone-lookup check both return `skipped`, `nyc_taxi_pipeline` skips dbt run, tests, Analytics publication, and docs generation. If the month is newly ingested or the zone lookup changed (`loaded`), dbt runs even if the other input was unchanged. This condition applies to future DAG runs after the branch change is deployed; it does not alter a run that was already in progress.
- **Backfill rerun with unchanged inputs:** `nyc_taxi_backfill` checks the mapped result for all six months. If every month returns `skipped`, it skips dbt run, tests, Analytics publication, and docs generation. If at least one month is newly ingested or reports drift, dbt runs after all ingestion tasks succeed. If any month reports failure, dbt is skipped and the summary task fails the DAG run.
- **Existing non-loaded batch with the same checksum:** the manifest reuses that batch ID and resumes the load.
- **Same month with a changed checksum:** the file is treated as a new batch; after successful load, the manifest marks prior loaded batches for that month as superseded. Review how downstream incremental dbt models should replace that month before relying on revised source files.
- **Bronze schema drift:** the loader detects new columns and adds them to the bronze table. The `col_or_null` dbt macro currently handles optional `airport_fee` and `cbd_congestion_fee` fields in staging. It is not a general automatic propagation mechanism for every newly added source field.
- **Failure after landing:** a failed bronze load records a failed manifest status, but the current retry path may download the source again rather than resuming from the already-landed MinIO object.

## 4. Lineage and audit

`bronze.ingestion_manifest` records the source month, URL and filename, checksum, file size, status, row count, schema hash/columns, timestamps, and error information. `batch_id` and `source_file` flow through the dbt models to the trip fact so a trip can be traced back to its ingestion batch.

## 5. Data quality boundary

TLC data is third-party operational data and may contain missing, implausible, or incorrectly recorded values. Schema and file checks do not certify trip-level accuracy. Silver flags record-level problems; approved metrics should disclose the status filters they apply. See the [data dictionary](data_dictionary.md) for the current flags and status policy.
