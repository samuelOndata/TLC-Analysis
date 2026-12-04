# Security, governance, and responsible use

## 1. Data ownership and permitted interpretation

The warehouse uses NYC TLC Yellow Taxi trip records and the TLC Taxi Zone Lookup. The project adds ingestion identifiers and quality classifications; it does not add rider or driver identity. The source is operationally reported trip data, not a complete measurement of New York travel.

Use the metrics to describe **recorded Yellow Taxi activity**. Do not present trip counts as unmet demand, service availability, or service quality without independent evidence. Do not infer an individual driver's earnings or profitability: the records do not identify drivers or include their costs. Card-tip measures exclude cash tips. TLC-reported `total_amount` is used as reported and must not be reconstructed by adding separate fee columns without a validated source-specific rule.

## 2. Quality states and approval

Silver retains source rows and marks them `valid`, `suspect`, or `invalid`. The detailed flag definitions and treatment of a missing/unknown `rate_code_id` are in the [data dictionary](data_dictionary.md). In brief, a missing rate code prevents a rate-specific classification but does not alone invalidate an otherwise valid trip; the code is shown in the Unknown category for rate analyses.

Two controls serve different purposes:

- **dbt tests** check model properties and declared business assertions. Airflow runs core models, then core tests, then the Analytics publication task. Failure of the test gate must prevent that run from replacing the published Analytics snapshot.
- **Monthly decision approval** is represented by `approved_for_decisions` in `analytics.dq_monthly_summary`. A month must be non-empty, reconcile to the loaded Bronze manifest, and meet the configured valid-trip-rate threshold. This is a business-data approval signal; it is not a summary of all dbt test results.

The five decision-oriented aggregates and `analytics.certified_trips` use approved months. The service/anomaly aggregate intentionally includes unapproved months so data stewards can investigate them; label those figures as diagnostics, not certified business results.

## 3. Database access boundaries

Passwords are supplied through environment variables. Role names and schema grants are defined in `infra/init-scripts/`; the grants are reapplied by the Compose initialization service so an existing PostgreSQL volume receives the Analytics-only Superset boundary.

| Role | Intended service | Access boundary |
|---|---|---|
| `airflow` | Airflow metadata | Owns/uses the Airflow metadata database; it is separate from warehouse analytics access. |
| `loader` | Python ingestion | Writes Bronze ingestion data and reference data; it does not need access to Gold or Analytics. |
| `transformer` | dbt | Reads Bronze and creates/updates Silver, Gold, and Analytics models. This is the warehouse write role. |
| `superset_reader` | Superset | `SELECT` on `analytics` only. Grants explicitly revoke Gold access to keep the BI boundary on curated models. |
| `ai_readonly` | Assistant API | `SELECT` on Analytics only; no Bronze, Silver, or Gold access. Queries are compiled by the API and use bound parameters. |

The optional Superset chart-builder service account is separate from the warehouse read-only role. It is a Superset application account used to prepare chart/dashboard drafts, not a role that grants warehouse write access. Its username, password, and dataset registration require local configuration; publication remains a human-reviewed action.

## 4. Secrets and local configuration

- `.env` contains local passwords and secret keys and must remain untracked.
- `.env.example` documents required variable names with placeholder values; replace them before starting a real environment.
- Compose injects the variables into the services that need them. Do not place live credentials in screenshots, logs, exported dashboard bundles, or the submission archive.
- Keep `SUPERSET_SECRET_KEY` stable for a persistent Superset metadata database. Use distinct passwords for the Superset metadata user, warehouse reader, ingestion loader, dbt transformer, and assistant reader.
- Ollama runs on the host by default; model weights are downloaded separately and are not stored in the project archive.

## 5. Assistant safeguards

The language model converts a user message into a structured request. It does not write SQL. The API checks metric and dimension names against the catalogue, validates dates and filters, rejects conflicting or unsupported requests, constructs read-only parameterized SQL, and applies result/time limits. The narrative is based on the returned query rows and includes the metric/source context. A model response never overrides these server-side checks.

Dashboard generation creates an unpublished draft from an allowed chart specification. The user reviews it before an explicit publish action. Requests for unsupported metrics, private rider/driver attributes, or unrestricted SQL must be refused without a warehouse query.

## 6. Audit and reproducibility

Ingestion records source month, checksum, file metadata, schema information, status, and batch lineage in `bronze.ingestion_manifest`. `batch_id` and `source_file` flow through the transformation models to Gold. dbt descriptions, tests, and lineage are included in the generated documentation site. Airflow task logs record stage outcomes; do not treat a successful ingestion alone as proof that the period is approved for decision use.

The security and evaluation checks are documented in the [evaluation pack](../tests/evaluation_pack.md). Local Compose credentials are development configuration, not an identity-management or internet-facing security design. Restrict service ports to a trusted local environment unless authentication and deployment controls are added.

## 7. Governance checklist for changes

Before adding a metric or dashboard:

1. Define its owner, formula, grain, eligible rows, dimensions, time basis, and caveats in `engineering/dbt/metric_catalogue.yml`.
2. Add or update dbt model descriptions and tests where appropriate.
3. Ensure the consuming dataset and account stay within the Analytics boundary.
4. Reconcile at least one representative result across dbt/PostgreSQL, Superset, and the assistant when all three surfaces expose it.
5. Update the evaluation pack and user-facing documentation; capture new demonstration evidence separately.
