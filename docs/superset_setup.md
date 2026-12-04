# Superset setup

## What Compose adds

The Compose stack now includes:

- `superset-db-init`, a lightweight PostgreSQL client container that creates or synchronizes a separate Superset metadata database and reapplies the warehouse role grants. It also works with an existing Postgres volume, where the Postgres image would otherwise skip its init scripts.
- `superset-init`, which upgrades Superset's metadata schema, creates the configured administrator only if it does not already exist, and initializes Superset roles.
- `superset`, the official `apache/superset:6.0.0` image, with a persistent `superset_home` volume and a localhost-only web port.

The stack uses the official Superset image; it does not build a custom Superset image. The image starts through Superset's bootstrap script and installs `psycopg2-binary` from `visualisation/superset/requirements-local.txt` at runtime so both the metadata database and warehouse PostgreSQL connection have a driver. This requires package-registry network access during startup. Example dashboards are disabled to avoid loading sample data.

## Before starting Compose

Copy `.env.example` to `.env` if you have not already, then set unique values for:

- `SUPERSET_SECRET_KEY`: keep this stable across restarts. Generate one with `openssl rand -base64 42`.
- `SUPERSET_ADMIN_PASSWORD`: password for the Superset administrator.
- `SUPERSET_DB_PASSWORD`: password for Superset's metadata database user.
- `SUPERSET_PASSWORD`: password for the separate read-only warehouse role `superset_reader`.

`SUPERSET_DB_PASSWORD` and `SUPERSET_PASSWORD` serve different accounts and databases. Do not reuse the metadata account to query the warehouse.

When you are ready to start the stack, run `docker compose up -d`. Superset will be available at <http://localhost:8088>. Sign in with `SUPERSET_ADMIN_USERNAME` and `SUPERSET_ADMIN_PASSWORD` from `.env`.

## Connect the warehouse in Superset

The Superset web service is initialized and ready. The warehouse connection and dashboard metadata live in Superset's metadata database, so they are lost if that volume is removed. An importable six-dashboard export is stored at [`visualisation/superset/exports/nyc_taxi_six_dashboards.zip`](../visualisation/superset/exports/nyc_taxi_six_dashboards.zip). It includes dashboard, chart, dataset, and connection metadata, but no warehouse rows or password.

For a fresh Superset metadata database, import the bundle after the `analytics` models have been built. The exact command and post-import connection step are in [`the bundle README`](../visualisation/superset/exports/README.md). The warehouse connection URI is:

```text
postgresql+psycopg2://superset_reader:<SUPERSET_PASSWORD>@postgres:5432/warehouse
```

If the password contains URI-special characters, URL-encode it before using the connection string. Use the Docker service hostname `postgres`, not `localhost`.

The bundled warehouse connection is exposed in SQL Lab so the database appears in its selector. If SQL Lab shows **No results**, open **Settings → Database Connections → NYC Taxi Warehouse (Analytics) → Edit**, enable **Expose in SQL Lab**, save, and reload SQL Lab. This option controls SQL Lab visibility; it does not prevent dashboards from using the database connection.

Register these analytics models as datasets:

- `analytics.certified_trips` for decision metrics; it contains only approved months.
- `analytics.dq_monthly_summary` for monitoring approved and unapproved months.
- `analytics.agg_executive_pulse` for Dashboard 1 (executive health and freshness).
- `analytics.agg_demand_rhythm` for Dashboard 2 (time-of-day and weekly demand).
- `analytics.agg_geography_routes` for Dashboard 3 (boroughs and routes).
- `analytics.agg_fare_payment_signals` for Dashboard 4 (fares, tips, payments, and rate codes).
- `analytics.agg_service_efficiency_anomalies` for Dashboard 5 (quality and service diagnostics, including unapproved months).
- `analytics.agg_city_airport_strategy` for Dashboard 6 (borough and airport strategy).

Use the governed metric expressions in [the metric catalogue](../engineering/dbt/metric_catalogue.yml) when adding or editing saved metrics. Do not add a dataset-wide `is_valid_trip = true` filter: it would make the valid-trip-rate denominator incorrect.

For aggregates with `period_grain`, filter to either `week` or `month` so period totals are not double-counted. Build ratios from summed component columns. In the executive aggregate, monthly manifest controls repeat for each borough and period; use `MAX`. Emissions are intentionally NULL until a documented factor is configured, and demand has no public-holiday flag until a holiday calendar is added.

## Access boundary

The warehouse role `superset_reader` has `SELECT` only on the `analytics` schema. `superset-db-init` applies `infra/init-scripts/03_grant_permissions.sql` on startup as well as during fresh database initialization, including revoking direct Gold access from an existing warehouse volume.
