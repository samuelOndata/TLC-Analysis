# Data dictionary

This dictionary reflects the current dbt models under `engineering/dbt/models/`. It focuses on model grain, lineage, and important fields; the dbt YAML files remain the detailed source for model and column tests.

## 1. Bronze: source-aligned records

### `bronze.yellow_trips`

One row per loaded source record. TLC source columns are lower-cased. The ingestion loader adds:

| Field | Meaning |
|---|---|
| `technical_row_id` | UUID primary key identifying this bronze row. |
| `batch_id` | Ingestion batch identifier, linked to the manifest. |
| `source_file` | Original monthly Parquet filename. |
| `source_month` | Source-file month as `YYYY-MM`. |
| `ingested_at` | UTC ingestion timestamp. |

Source fields include `vendorid`, `tpep_pickup_datetime`, `tpep_dropoff_datetime`, `trip_distance`, location IDs, payment/rate codes, fare components, and `total_amount`. Optional newer fee columns can be absent from older source files.

### `bronze.ingestion_manifest`

One record per source-month/checksum batch. It tracks status, file metadata, schema hash and columns, row count, timestamps, and errors.

### `bronze.taxi_zone_lookup`

The taxi-zone reference data, including location ID, borough, zone name, service zone, and source checksum.

## 2. Silver: typed and quality-annotated trips

### `silver.stg_yellow_trips`

A view over bronze that renames fields and casts timestamps, numeric amounts, and coded fields. It carries `bronze_row_id`, `batch_id`, `source_file`, `source_month`, and `ingested_at`. The current staging model exposes `airport_fee` and `cbd_congestion_fee` as nullable fields when absent from bronze.

#### `rate_code_id` meaning and current handling

TLC defines the rate code as the final rate in effect at the end of the trip: `1` standard, `2` JFK, `3` Newark, `4` Nassau/Westchester, `5` negotiated fare, `6` group ride, and `99` null/unknown. See the [TLC Yellow Taxi data dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf).

The current staging model casts `ratecodeid` directly to a small integer. An empty source value therefore remains SQL `NULL`; it is distinct from the explicit source code `99`. In the intermediate model, `flag_missing_rate_code` marks SQL `NULL`, `flag_unknown_rate` marks SQL `NULL` or TLC code `99`, and `flag_unsupported_rate_code` marks any other code outside `1-6` and `99`. Only an unsupported code makes the trip `suspect`; missing/unknown classification alone does not change trip status. The fact model maps a missing or unsupported code to the Unknown dimension member `99`, while Silver retains the original nullable value and flags.

This means a missing code prevents a rate-specific classification. It does not, by itself, establish that the recorded trip, timestamps, or amount are invalid. Project policy: keep the trip eligible for non-rate metrics when its other checks pass; show it in the Unknown bucket for rate-specific charts and preserve the missing-code flag.

Rate-code counts for the six-month demonstration backfill, queried 2026-12-01:

| Source month | SQL NULL rate codes | Explicit `99` codes |
|---|---:|---:|
| 2024-10 | 393,895 | 43,681 |
| 2024-11 | 373,674 | 42,426 |
| 2024-12 | 326,291 | 42,116 |
| 2025-01 | 540,149 | 41,963 |
| 2025-02 | 806,937 | 39,132 |
| 2025-03 | 916,663 | 43,988 |

These counts describe the six-month demonstration backfill (October 2024–March 2025) at the time of the query. A separate April 2025 manual monthly-pipeline run was ingested on 2026-12-04, so April is not represented in this table. Counts may change if source files are replaced or the warehouse is rebuilt.
I counted the field directly in each landed Parquet file and in `bronze.yellow_trips`; the monthly SQL `NULL` and `99` counts match in both places. The missing values are present in the source files, rather than being introduced by dbt staging.

### `silver.stg_taxi_zones`

A view that normalises TLC `N/A` placeholders to `Unknown`, exposes `zone_id`, `borough`, `zone_name`, `service_zone`, and derives `is_airport` from zone names and airport IDs.

### `silver.int_trips_validated`

Incremental table at one row per bronze row. It retains rows and adds:

| Field | Meaning |
|---|---|
| `trip_key` | Surrogate key generated from the duplicate key and duplicate rank. |
| `duration_min` | Drop-off minus pickup time in minutes. |
| `speed_mph` | Distance divided by elapsed hours when drop-off follows pickup. |
| `is_duplicate` | Marks later rows sharing the configured trip duplicate key. |
| `flag_null_timestamp`, `flag_null_zone` | Missing pickup/drop-off timestamp or zone. |
| `flag_unknown_payment` | Payment code outside the configured accepted codes. |
| `flag_missing_rate_code` | Source rate code is SQL `NULL`; does not alone change trip status. |
| `flag_unknown_rate` | Rate code is SQL `NULL` or TLC code `99`; rate-specific classification is unknown. |
| `flag_unsupported_rate_code` | Non-null rate code outside `1-6` and `99`; makes the trip suspect. |
| `flag_negative_amount` | Negative fare, total, tip, or toll amount. |
| `flag_zero_distance` | Distance is zero or negative. |
| `flag_pickup_after_dropoff` | Drop-off is at or before pickup. |
| `flag_unrealistic_duration`, `flag_implausible_speed` | Duration or speed exceeds configured limits. |
| `flag_out_of_period` | Pickup month differs from the source month. |
| `quality_status` | `invalid`, `suspect`, or `valid`, assigned from the flags. |

The policy in the model is **retain and flag**. `invalid` covers duplicates, missing timestamps/zones, nonpositive time order, negative amounts, and out-of-period pickup. `suspect` covers zero distance, excessive duration/speed, unknown payment codes, and unsupported rate codes. A missing rate code or explicit `99` remains flagged but does not alone make a trip suspect. Gold retains all statuses; consumers must filter according to the metric definition. Rate-specific charts should show these records in the Unknown category rather than assign them to a known rate.

Because `int_trips_validated` is incremental, apply this policy change to already-loaded months with a full refresh of the intermediate model and its descendants before relying on updated Gold statuses or monthly quality rates. The model is configured to append newly introduced flag columns on subsequent runs.

## 3. Gold: trip star schema

### `gold.fct_trip`

Grain: one trip record carried forward from the validated intermediate model. It includes `trip_key`, bronze lineage fields, date/time keys, pickup/drop-off zone IDs, payment/rate codes, trip measures, raw timestamps, `quality_status`, and `is_valid_trip`.

The model maps unsupported or out-of-range zone, payment, and rate codes to the configured Unknown members while preserving the source code in Silver. It does not currently filter out non-valid rows.

### Dimensions

| Model | Grain and purpose |
|---|---|
| `gold.dim_date` | One row per calendar date, with date key, year/month, weekday, and weekend fields. |
| `gold.dim_time` | One row per minute of day, with time key and service period. |
| `gold.dim_zone` | One row per TLC zone with borough, zone name, service zone, and airport flag. |
| `gold.dim_pickup_zone` | Pickup role-playing view over `dim_zone`. |
| `gold.dim_dropoff_zone` | Drop-off role-playing view over `dim_zone`. |
| `gold.dim_payment_type` | Payment code and name from a dbt seed. |
| `gold.dim_rate_code` | Rate code and name from a dbt seed. |

## 4. Analytics model

`analytics.dq_monthly_summary` compares manifest bronze row counts with fact row counts by source month and reports valid/suspect/invalid counts, valid-trip rate, approval result, approval reason, and refresh time. A month is approved for decision-making only when it has fact rows, its fact count matches the loaded manifest count, and its valid-trip rate meets `min_valid_rate`. Missing manifest counts or mismatched counts fail closed (`approved_for_decisions = false`). This is a monthly business-data gate, not a record of whether every dbt test passed.

### `analytics.certified_trips`

Materialized, row-level dataset for Superset at one row per Gold fact trip. It contains only months marked approved by `dq_monthly_summary`, but preserves valid, suspect, and invalid rows within those months. This lets quality metrics use the full denominator while metric helper columns apply each business metric's eligibility rules. Do not apply a dataset-wide `is_valid_trip = true` filter; use the catalogue's expressions. The scheduled Airflow DAG rebuilds this table after dbt tests succeed, so a failed run leaves the last published snapshot available. The data-quality view remains available for all months, including unapproved months.

### Dashboard aggregate models

All six dashboard aggregates are materialized tables in `analytics` and can be registered as separate Superset datasets. Five decision dashboards read approved-month trips through `certified_trips`; the service-efficiency aggregate reads all Gold/Silver trip rows so it can diagnose unapproved months too.

| Model | Grain and use |
|---|---|
| `analytics.agg_executive_pulse` | Source month, week/month period, pickup borough; trip/revenue/fare/distance/duration and monthly ingestion/reconciliation controls. Select one period grain. Monthly controls repeat across rows; use `MAX`, never sum. |
| `analytics.agg_demand_rhythm` | Pickup date, hour, pickup borough, weekend, and airport-trip segment; counts, active hours, trips per active hour, distance, and duration. A public-holiday calendar is not yet present. |
| `analytics.agg_geography_routes` | Source month, week/month period, pickup/drop-off borough and zone, airport flags; route volume and additive financial/distance/duration components. Compute ratios from sums. |
| `analytics.agg_fare_payment_signals` | Pickup month/hour/borough, payment, rate, weekend, fare band, and distance band; fare and charge components plus card-tip numerator/denominator. Fare/distance buckets are project analysis bands. |
| `analytics.agg_service_efficiency_anomalies` | Source month, vendor, pickup borough/zone, drop-off zone, payment, rate, and pickup hour; quality flag counts and trip diagnostics. Includes unapproved source months. Duration baseline uses up to three preceding observed monthly groups. |
| `analytics.agg_city_airport_strategy` | Pickup date/month/hour and pickup/drop-off borough/zone with airport flags and geography segment; airport volume, revenue, distance, and duration. Estimated emissions remain NULL until a documented kg-per-mile factor is configured. |

Superset's `superset_reader` has SELECT only on `analytics`. The grant script covers existing analytics tables and default SELECT grants for future dbt tables created by `transformer`.
