# AI analytics assistant

The AI feature has two containers: a **Next.js** web client at `http://localhost:3000` and a **FastAPI** service at `http://localhost:8000`. The API talks to PostgreSQL using the existing `ai_readonly` role and only reads the governed `analytics` schema. Trips requests use `analytics.agg_demand_rhythm` when their dimensions fit that aggregate. Full-month TLC-reported revenue requests grouped by pickup borough or month use `analytics.agg_executive_pulse` and filter to approved months. Other metric shapes still query `analytics.certified_trips` and can reach the statement timeout on a large dataset. Ollama runs on the Windows host by default; model weights are not downloaded into Docker.

## Request flow and safeguards

1. The browser sends the question and session id to the Next.js API proxy. The Ollama address, Superset credentials, and database password stay on the server side.
2. FastAPI asks the configured model for a Pydantic-validated `ReportSpec`. It supplies the metric catalogue and dimension allowlist; the model cannot return SQL.
3. FastAPI rejects unknown metrics/dimensions, incompatible metric/dimension combinations, unsupported dates, unapproved date ranges, and unsupported filters. SQL is compiled from trusted expressions in `engineering/dbt/metric_catalogue.yml`; filter values are bound parameters.
4. PostgreSQL executes a read-only aggregate against approved analytics data with a statement timeout and row limit. The response includes metric definitions, dates, filters, the actual source model, returned rows, and a chat chart preview.
5. The model receives only those aggregate rows to produce a schema-validated explanation. If the narrative call fails, the API returns a simple factual fallback.
6. The preview does not write to Superset. The user can explicitly create an unpublished dashboard, inspect it in Superset, then confirm publication. The publisher creates a new dashboard and links its saved chart; it does not replace an existing dashboard. Only an explicit confirmation publishes it.

The app keeps chat context and unpublished-draft references in memory. Restarting `ai-app` clears them. It is bound to localhost in Compose and has no user authentication; keep it on a trusted local machine.

## Ollama on the host

Install and start Ollama on Windows, then download the configured lightweight model once:

```powershell
ollama pull qwen3:1.7b
```

The Compose default is `AI_LLM_BASE_URL=http://host.docker.internal:11434` and `AI_MODEL=qwen3:1.7b`, a small local model. Change these in `.env` if the host URL or model differs. The app uses Ollama's `/api/chat` structured output mode for the plan and narrative. No `ollama` service or model volume is added to Compose, avoiding a second model copy in Docker.

## Superset chart-draft setup

Analysis and chart previews work independently of Superset write permissions. To stage/publish a chart draft:

1. Import [`visualisation/superset/exports/nyc_taxi_six_dashboards.zip`](../visualisation/superset/exports/nyc_taxi_six_dashboards.zip) after the Analytics models exist. The bundle registers `analytics.agg_executive_pulse` and its governed metrics.
2. Create a dedicated Superset account and a limited `AI Chart Builder` role. Grant datasource access only to `analytics.agg_executive_pulse`, plus the chart create/edit, dashboard create/edit, CSRF, and explore permissions. Do not use the Superset administrator account.
3. Set `AI_SUPERSET_USERNAME`, `AI_SUPERSET_PASSWORD`, and `AI_SUPERSET_DATASET_ID` in `.env`. The dataset id is shown in the Superset dataset URL and can differ after a fresh metadata database. `AI_SUPERSET_URL` is the Docker-internal API address; `AI_SUPERSET_PUBLIC_URL` is the browser-facing dashboard address (default `http://localhost:8088`).

The publisher creates the chart and dashboard through the Superset REST API, saves the chart query context, attaches the chart to the dashboard, and leaves the dashboard unpublished. The chat's explicit publish confirmation is the only step that publishes it. Current Superset templates cover Trips, TLC-reported revenue, and valid-trip rate on weekly/monthly lines; borough pies and number/table views can also be staged. Categorical bars, other metrics, and comparison-period requests remain chat previews.

## Configuration

Copy `.env.example` to `.env` and retain the existing `AI_PASSWORD` value for PostgreSQL's `ai_readonly` login. The added settings are:

| Variable | Default | Purpose |
| --- | --- | --- |
| `AI_API_PORT` | `8000` | Host port for the FastAPI service |
| `AI_WEB_PORT` | `3000` | Host port for the Next.js UI |
| `AI_LLM_BASE_URL` | `http://host.docker.internal:11434` | Host Ollama API |
| `AI_MODEL` | `qwen3:1.7b` | Planner/explainer model name |
| `AI_STATEMENT_TIMEOUT_MS` | `8000` | PostgreSQL statement timeout |
| `AI_QUERY_ROW_LIMIT` | `100` | Maximum grouped rows returned |
| `AI_SUPERSET_USERNAME` / `AI_SUPERSET_PASSWORD` | empty | Limited Superset chart-builder account |
| `AI_SUPERSET_DATASET_ID` | `1` | Registered `analytics.agg_executive_pulse` Superset dataset id |

When ready, build and start the two new services with `docker compose up -d --build ai-app ai-web`. The API's OpenAPI page is at <http://localhost:8000/docs>.

## Current boundaries

- Only metrics in the YAML catalogue and dimensions declared there can be queried.
- The AI database account has analytics-schema access only. `infra/init-scripts/03_grant_permissions.sql` also grants future analytics objects; run the existing `superset-db-init` bootstrap service against an existing database volume to apply changed grants.
- Date ranges are checked against approved source months. Public-holiday classification is unavailable because the project does not include a holiday calendar.
- Explicit ISO dates and named month/year phrases are resolved deterministically from the user's message after the model returns its plan. This prevents a model that omits the period from silently expanding a month-specific question to the entire approved period. A month-only follow-up inherits the year from the previous validated request. Unsupported or reversed ranges are rejected by request validation.
- Each query is limited to three metrics, three dimensions, eight equality filters, 100 result rows by default, and an eight-second database statement timeout. Trips can use `agg_demand_rhythm`, and supported full-month revenue breakdowns can use `agg_executive_pulse`; other metric requests may query the row-level certified table and hit the timeout on a large dataset.
- The AI/project evaluation pack contains 22 cases, expected interpretations and behaviors, observed outcomes, recorded failures/improvements, live API smoke tests, and a read-only full-project smoke command. It is in [`tests/evaluation_pack.md`](../tests/evaluation_pack.md); reproducible commands and sample output are in [`tests/README.md`](../tests/README.md) and [`tests/sample_test_output.txt`](../tests/sample_test_output.txt). Some model and Superset cases use controlled mocks; see the pack for coverage boundaries.
- The Superset draft integration depends on a manually configured limited API account and dataset id. The current templates cover three metrics; broader metric-to-aggregate mappings remain to be implemented.
