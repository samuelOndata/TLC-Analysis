# Submission evidence checklist

This checklist separates captures already supplied from evidence still to collect. The supplied images are stored in [`docs/evidence/`](evidence/). Several are useful progress records, but they do not prove that a task or dashboard has passed final validation. Redact passwords, tokens, personal account details, and unrelated desktop content before adding any new captures.

## 1. Docker Compose startup and health

The supplied Docker Desktop image shows the stack running, but it is a mid-run snapshot, the service list is cut off, and it does not prove a clean start with every service healthy. Capture `docker compose ps` or Docker Desktop after a clean startup, with all application services visible.

![Docker Desktop containers](evidence/01_docker_compose_services.png)

## 2. Airflow ingestion success

The backfill log shows 6 months ingested, 0 skipped, 0 failed, 1 drift event, and 22,346,537 rows. The reference-data run summary is included as a separate successful DAG capture.

![Backfill summary](evidence/02_airflow_backfill_summary.png)

![Reference data DAG success](evidence/03_airflow_reference_data_success.png)

## 3. Idempotent rerun or recovery

No supplied screenshot proves that the same April 2025 source checksum was skipped, or shows a failed task recovering on retry. Capture the `ingest` task log with the target month and `skipped` result/checksum, or show the failed attempt and successful retry together.

**Image:** _Still needed._

## 4. dbt quality gate and generated documentation

The supplied April rerun image is an intermediate state, not evidence that the dbt quality gate passed. At the time of the capture, `dbt_run_month` was running. The current Airflow metadata check later showed `dbt_run_month` succeeded while `dbt_test_month` was still running. Capture a completed successful test summary and Analytics publication after both finish.

![April rerun: dbt task in progress, not a passing-gate result](evidence/04_april_rerun_dbt_in_progress.png)

### Open the dbt docs site and capture lineage

The generated site files already exist under `engineering/dbt/target/`. First wait for Airflow's `dbt_docs_generate` task to turn green for the run you want to document. Then, from the repository root in PowerShell, run:

```powershell
python -m http.server 8081 --directory engineering/dbt/target
```

Keep that terminal open and visit <http://localhost:8081>. Capture the page with the dbt project/model list and lineage graph visible; expand a model if needed to show its description and upstream/downstream relationships. Stop the server with `Ctrl+C`. Do not use `file://` to open `index.html`, because the dbt docs site loads its manifest and catalog as web resources.

**dbt docs screenshot:** _Still needed._

## 5–10. Six Superset dashboards

The supplied images show the dashboard titles and populated KPI/chart areas. Some show yellow warning icons, and the date filter is not demonstrated, so treat these as visual captures only until the warnings are understood and the date filter is checked. Recapture any dashboard that still shows a warning or error in the final review.

### 01 Executive Pulse

![01 Executive Pulse](evidence/06_dashboard_01_executive_pulse.png)

### 02 Demand Rhythm

![02 Demand Rhythm](evidence/07_dashboard_02_demand_rhythm.png)

### 03 Geography and Route Opportunities

![03 Geography and Route Opportunities](evidence/08_dashboard_03_geography_routes.png)

### 04 Fare, Payment and Customer Signals

![04 Fare, Payment and Customer Signals](evidence/09_dashboard_04_fare_payment.png)

### 05 Service Efficiency and Anomalies

![05 Service Efficiency and Anomalies](evidence/10_dashboard_05_service_anomalies.png)

### 06 City and Airport Strategy

![06 City and Airport Strategy](evidence/11_dashboard_06_city_airport.png)

The dashboard-list image is supplementary: it shows the six published dashboards and several AI drafts, but does not replace the individual dashboard captures.

![Superset dashboard list](evidence/05_superset_dashboard_list.png)

## 11. Assistant grounded answer and follow-up

No assistant chat screenshot was supplied. Capture a supported question with its answer, metric/source details and result chart, followed by a multi-turn request that changes one filter while preserving the measure and period.

**Image:** _Still needed._

## 12. Assistant safeguard or unpublished draft

This Superset screenshot shows a rendered AI chart with a visible **Draft** badge, so it proves the dashboard remains unpublished. For the technical demonstration, also capture the assistant's draft request and review/publish step if you want to show the complete flow.

![Unpublished AI dashboard draft](evidence/12_superset_ai_draft.png)

## 13. Metric reconciliation

No reconciliation screenshots were supplied. Capture the same metric, period, and filters in dbt/PostgreSQL, Superset, and the assistant. The values must agree; use the detailed record in [`metric_reconciliation_record.md`](metric_reconciliation_record.md) to select the comparison.

**Images:** _Still needed: one per surface, or a readable composite._

## Live demonstration

The exam also asks you to demonstrate an Airflow run, dbt lineage and quality-test response, a consistent metric across tools, a governed assistant result, an unpublished dashboard draft and an honest refusal. Record a short walkthrough or prepare a live walkthrough; a screenshot does not replace that demonstration.

**Recording or walkthrough reference:** _Still needed._

## Capture status

- [ ] Clean Compose startup with all services healthy (a running snapshot is attached)
- [x] Successful backfill and reference-data run captures attached
- [ ] Idempotent skip or recovery proof
- [ ] Completed core dbt tests and Analytics publication
- [ ] dbt docs lineage screenshot
- [x] Six dashboard captures attached; warning and date-filter checks remain
- [ ] Assistant grounded answer and follow-up
- [x] Superset AI draft shown as unpublished; chat-side review flow remains
- [ ] Metric reconciliation across dbt/PostgreSQL, Superset, and assistant
- [ ] Live demonstration evidence
