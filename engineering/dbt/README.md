# dbt model documentation

Model and column descriptions live beside the dbt project in the YAML files under
`models/` (`_sources.yml`, `_staging.yml`, `_intermediate.yml`, `_marts.yml`, and
`_analytics.yml`). The generated documentation site combines those descriptions with
the dbt manifest, warehouse catalog, and model lineage.

## Generate the documentation

Both `nyc_taxi_backfill` and the scheduled `nyc_taxi_pipeline` DAG run this command
after the core dbt tests pass and the Analytics models are published, when their
ingestion inputs have changed. A rerun with unchanged inputs skips the dbt chain
and documentation generation. The result is written under
`engineering/dbt/target/` on the host because the dbt project is bind-mounted into
the Airflow containers. A failed docs task is visible separately from the core dbt
test and analytics publication tasks.

For a manual refresh, start the Compose services and make sure the warehouse already
contains the dbt models. From the repository root, run:

```powershell
docker compose exec airflow-scheduler bash -lc "cd /opt/airflow/dbt && dbt docs generate --profiles-dir /opt/airflow/dbt"
```

The command writes `index.html`, `manifest.json`, and `catalog.json` into
`engineering/dbt/target/` on the host through the mounted project directory. The
catalog step connects to PostgreSQL, so the warehouse must be reachable and the dbt
profile must be configured.

## Open the generated site

From the repository root, serve the generated files over HTTP:

```powershell
python -m http.server 8081 --directory engineering/dbt/target
```

Then open <http://localhost:8081>. Stop the local server with `Ctrl+C` when finished.

## Refresh the portable export

After generating the site, update the checked-in documentation bundle:

```powershell
Compress-Archive -Path engineering/dbt/target/index.html, engineering/dbt/target/manifest.json, engineering/dbt/target/catalog.json -DestinationPath docs/dbt_docs_site.zip -Force
```

The portable bundle is linked from [`docs/README.md`](../../docs/README.md). Regenerate
it whenever model/column descriptions or dbt models change. `target/` is a local build
directory and is intentionally not part of the source archive.
