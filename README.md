# TLC Analysis — NYC Yellow Taxi Warehouse

An end-to-end data warehouse and governed analytics assistant for NYC TLC Yellow Taxi records. It combines idempotent file ingestion, PostgreSQL warehouse layers, dbt transformations and quality checks, six Superset dashboards, and an optional chat interface that answers questions from an approved metric catalogue.

## What this project answers

The project supports operational and strategic questions about trip demand, routes, fares, payment signals, service anomalies, and airport activity. The source records describe trips, not riders or drivers; volume is a proxy for recorded activity and should not be read as unmet need or service quality on its own. The current demonstration period is October 2024–March 2025.

## Architecture and data flow

```text
NYC TLC monthly Parquet + taxi-zone lookup
                    │
                    ▼
        Airflow ingestion → MinIO landing
                    │
                    ▼
 PostgreSQL Bronze → dbt Silver → dbt Gold star schema
                                      │
                       dbt tests ────┤ (gate)
                                      ▼
                     approved Analytics models
                         ├─ Superset dashboards
                         └─ FastAPI + Next.js chat
                                  └─ Ollama model on host
```

Bronze preserves source rows and ingestion lineage. Silver casts and flags records, retaining suspect and invalid rows for audit. Gold models trips at one row per trip and their dimensions. A monthly quality view compares loaded Bronze counts with fact counts and applies the configured valid-rate threshold. The `nyc_taxi_backfill` DAG runs core dbt models, tests them, and only then publishes analytics; a failed test prevents that run from replacing the published analytics snapshot. The `nyc_taxi_pipeline` DAG is scheduled monthly (day 5 at 06:00 UTC).

See [architecture](docs/architecture.md), [source contract](docs/source_contract.md), [data dictionary](docs/data_dictionary.md), and the [star schema](docs/star_schema.md) for implementation details and policies.

## Repository map

| Path | Contents |
|---|---|
| `ingestion/` | TLC downloads, MinIO landing, Bronze loading, manifest and reference data |
| `orchestration/airflow/dags/` | Scheduled pipeline, one-shot backfill, reference-data workflows |
| `engineering/dbt/` | dbt project, tests, macros, seeds, 12-metric catalogue and six dashboard aggregates |
| `visualisation/superset/` | Superset configuration, dashboard export bundle, and setup notes |
| `app/` | FastAPI API, metric planner/query compiler and Superset draft integration |
| `web/` | Next.js chat interface |
| `tests/` | AI API regression suite, evaluation pack and sample output |
| `docs/` | Project, data, governance, diagram, AI, evaluation and limitation notes |

## Local setup

### Prerequisites

- Docker Desktop with Docker Compose and enough available disk/RAM for PostgreSQL and the selected source months.
- Windows users should have Docker Desktop's WSL2 backend healthy before starting the stack.
- Ollama on the host is optional for chat. It is not part of the Compose stack and its model weights are downloaded separately.
- The current backfill spans six full months. The repository does not include a reduced sample dataset, so first ingestion can use substantial disk and database resources. dbt is configured with one thread by default to reduce concurrent warehouse pressure.

### Configure and start

1. Copy the environment and dbt configuration templates from the repository root. Choose the commands for your shell; they leave any existing local settings untouched.

   **Windows PowerShell:**

   ```powershell
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   if (-not (Test-Path engineering/dbt/profiles.yml)) { Copy-Item engineering/dbt/profiles.yml.example engineering/dbt/profiles.yml }
   if (-not (Test-Path engineering/dbt/.user.yml)) { Copy-Item engineering/dbt/.user.yml.example engineering/dbt/.user.yml }
   ```

   **Linux/macOS (Bash):**

   ```bash
   [ -e .env ] || cp .env.example .env
   [ -e engineering/dbt/profiles.yml ] || cp engineering/dbt/profiles.yml.example engineering/dbt/profiles.yml
   [ -e engineering/dbt/.user.yml ] || cp engineering/dbt/.user.yml.example engineering/dbt/.user.yml
   ```

   Replace the example credentials and secrets in `.env`; keep `.env` private. The local dbt files are ignored by Git. `profiles.yml` reads the warehouse credentials from the `DBT_*` variables in `.env`.
2. For the local AI assistant, install/start Ollama and pull the configured model once:

   ```powershell
   ollama pull qwen3:1.7b
   ```

   Change `AI_MODEL` in `.env` if you choose another model.
3. Build and start the Compose project:

   ```powershell
   docker compose up -d --build
   docker compose ps
   ```

4. Open the local services:

   | Service | URL |
   |---|---|
   | Airflow | <http://localhost:8080> |
   | Superset | <http://localhost:8088> |
   | Taxi Insight Hub | <http://localhost:3000> |
   | FastAPI docs | <http://localhost:8000/docs> |
   | MinIO console | <http://localhost:9001> |
   <!-- | pgAdmin | <http://localhost:5050> | -->

   Credentials are set in `.env.example` and overridden through `.env`. Change all development defaults before sharing or exposing the services.

5. Run `nyc_taxi_reference_data` once to load the taxi-zone lookup. Trigger `nyc_taxi_backfill` manually for the configured historical months. The scheduled `nyc_taxi_pipeline` is for monthly refreshes; it is not the initial historical backfill. Follow the [Superset setup guide](docs/superset_setup.md) to import the dashboards after Analytics tables exist.

## Warehouse and quality policy

- **Bronze:** source-aligned records, technical row IDs, checksums, batch IDs and ingestion manifest.
- **Silver:** typed records with record-level quality flags. The project retains and flags duplicate, invalid and suspect rows rather than silently dropping them.
- **Gold:** trip fact and date, time, zone, payment and rate dimensions. Unknown source codes map to explicit Unknown dimension members; rate-code absence does not invalidate a trip by itself.
- **Analytics:** only approved source months feed `analytics.certified_trips` and the five decision-focused dashboard aggregates. `analytics.agg_service_efficiency_anomalies` also includes unapproved months for diagnosis, so label those results as quality diagnostics rather than certified business results.
- Tests are a publication gate in the Airflow flow. The monthly approval flag is a separate business-data gate based on reconciliation and the valid-trip-rate threshold; it does not mean every dbt test passed.

The detailed rules and caveats live in the [data dictionary](docs/data_dictionary.md), [metric catalogue](engineering/dbt/metric_catalogue.yml), and [governance note](docs/governance.md).

## Six Superset dashboards

The importable bundle is [`visualisation/superset/exports/nyc_taxi_six_dashboards.zip`](visualisation/superset/exports/nyc_taxi_six_dashboards.zip). Its export contains six dashboards, 39 charts (19 KPI cards and 20 supporting charts), six Analytics datasets and connection metadata (the warehouse password is omitted). The dashboard themes are:

1. **Executive Pulse** — valid trips, TLC-reported revenue and valid-trip rate, with weekly/monthly trends, borough contribution, and data approval/reconciliation/freshness context.
2. **Demand Rhythm** — valid trips, airport-trip share and average distance, with pickup-hour, weekday and borough demand patterns.
3. **Geography and Route Opportunities** — valid trips, TLC-reported revenue and revenue per valid trip, with top pickup zones, borough revenue and route comparison.
4. **Fare, Payment and Customer Signals** — reported revenue, average base fare, card tip rate and revenue per mile, with fee trends, payment mix and fare/rate/distance segments.
5. **Service Efficiency and Anomalies** — source rows, suspect/invalid records and quality-flag events, with monthly quality and route-duration diagnostics.
6. **City and Airport Strategy** — valid trips, airport-trip share and TLC-reported revenue, with monthly airport patterns and geography-segment detail.

The detailed chart list and KPI definitions are in [`visualisation/superset/exports/README.md`](visualisation/superset/exports/README.md). These dashboards frame decisions; they do not establish causation. Executive and geography KPI totals use monthly grain to avoid adding weekly and monthly rows together. The service/anomaly dashboard intentionally includes unapproved months for diagnostics and should be read as a quality view. Import instructions and caveats are in the [Superset guide](docs/superset_setup.md). Recheck every chart in the target Superset instance after import; visualization-plugin or version differences can affect rendering.

## Governed AI assistant

The Next.js UI sends questions to FastAPI. The configured local Ollama model converts a question into a validated request using the [12-metric catalogue](engineering/dbt/metric_catalogue.yml); it does not write SQL. The API checks supported metrics, dimensions, dates and filters, compiles parameterized read-only queries, limits result size/time, and returns the rows with definitions and provenance. A narrative is grounded in those query results. The chat can prepare an unpublished Superset dashboard draft for review; publication requires an explicit user confirmation and a separately configured limited chart-builder account.

The API currently has faster aggregate routes for trip demand and selected full-month revenue questions. Some other valid metric/dimension combinations still query row-level `analytics.certified_trips` and may exceed the database statement timeout. The chat's in-memory conversation and draft state resets when `ai-app` restarts. See [AI assistant setup and boundaries](docs/ai_assistant.md).

## Automated evaluation

The Q10 evaluation pack contains 22 cases with expected intent, metric/filter interpretation, expected behavior and observed outcomes, including a read-only full-project smoke test. Reproducible offline and live commands and sample output are in [`tests/README.md`](tests/README.md) and [`tests/sample_test_output.txt`](tests/sample_test_output.txt). Run the offline suite with:

Create the environment:

```sh
python -m venv .venv
```

Activate it in your shell:

```powershell
.\.venv\Scripts\Activate.ps1
```

```bash
source .venv/bin/activate
```

Then install dependencies and run the offline suite:

```sh
python -m pip install -r tests/requirements.txt
python -m pytest -q
```

The live smoke test requires the running services and Ollama and is explicitly enabled with `AI_E2E=1`. It is not part of the offline command.

For an end-to-end smoke across Airflow/DAG discovery, MinIO, all warehouse layers, Superset dashboards/SQL Lab and chat, run the full-project command documented in [`tests/README.md`](tests/README.md) with `PROJECT_E2E=1`. It leaves warehouse data unchanged but records a SQL Lab query in Superset metadata.

## Evidence

The repository includes the dashboard export, metric catalogue, AI evaluation matrix, generated dbt docs site, test output and metric reconciliation record. Screenshots and the live-demonstration checklist are in [`docs/evidence_checklist.md`](docs/evidence_checklist.md).

The recorded live demonstration walks through the Airflow and dbt pipeline, Superset dashboards, cross-surface metric reconciliation, and the governed assistant. [Download the live demonstration video](https://github.com/samuelOndata/TLC-Analysis/releases/download/v1.0/Quick.Live.Demonstration.mp4) from GitHub Releases.

To generate and view the dbt model documentation site, follow [`engineering/dbt/README.md`](engineering/dbt/README.md). The model and column descriptions are maintained in the YAML files alongside the dbt models; the generated site export is [`docs/dbt_docs_site.zip`](docs/dbt_docs_site.zip).

See [documentation index](docs/README.md), [known limitations](docs/limitations.md), [submission evidence checklist](docs/evidence_checklist.md), [evaluation cases](tests/evaluation_pack.md), [prompt comparison results](docs/prompt_variants.md), and the [metric reconciliation record](docs/metric_reconciliation_record.md).
