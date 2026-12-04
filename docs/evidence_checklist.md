# Submission evidence checklist

This checklist separates captures already supplied from evidence still to collect. The supplied images are stored in [`docs/evidence/`](evidence/). Several are useful progress records, but they do not prove that a task or dashboard has passed final validation. Redact passwords, tokens, personal account details, and unrelated desktop content before adding any new captures.

## 1. Docker Compose startup and health

The latest Docker Desktop image shows the full 11-item Compose project: all long-running application services have green running indicators, while the one-shot `*-init` containers are stopped after their initialization work. The screenshot does not display Docker health-check labels, so use `docker compose ps` if explicit `healthy` status evidence is required.

![Full Compose project running](evidence/24_docker_compose_stack_running.png)

## 2. Airflow ingestion success

The backfill log shows 6 months ingested, 0 skipped, 0 failed, 1 drift event, and 22,346,537 rows. The reference-data run summary is included as a separate successful DAG capture.

![Backfill summary](evidence/02_airflow_backfill_summary.png)

![Reference data DAG success](evidence/03_airflow_reference_data_success.png)

## 3. Idempotent rerun or recovery

The first Airflow capture demonstrates the conditional path: both inputs report `skipped`, `dbt=skipped (inputs unchanged)`, and `dbt_not_needed` succeeds while the dbt tasks are skipped. The second capture's `ingest` XCom identifies the target as April 2025 and reports `status='skipped'` with `error='already_ingested'` and its batch ID. This is evidence that the same already-loaded batch was not ingested again; the checksum value itself is not displayed. The separate `row_count` and `schema_hash` XCom cells show UI loading errors, but the overall `return_value` with the relevant result is visible.

![Unchanged inputs route around dbt](evidence/15_airflow_unchanged_inputs_skip_dbt.png)

![April 2025 ingestion skipped as already ingested](evidence/18_airflow_april_2025_already_ingested_xcom.png)

## 4. dbt quality gate and generated documentation

The supplied April rerun image is an intermediate state, not evidence that the dbt quality gate passed. The later rerun evidence is documented in section 3. The `dbt_test_month` capture shows all 59 core data tests passing, with zero warnings/errors/skips and exit code 0. The `publish_analytics` capture shows the downstream Analytics dbt step completing successfully: 8 of 8 Analytics models passed and the command exited with code 0.

![April rerun: dbt task in progress, not a passing-gate result](evidence/04_april_rerun_dbt_in_progress.png)

![Core dbt test summary: 59 passed](evidence/25_airflow_dbt_core_tests_59_pass.png)

![Analytics models published successfully](evidence/19_airflow_publish_analytics_success.png)

### Open the dbt docs site and capture lineage

The generated site files already exist under `engineering/dbt/target/`. First wait for Airflow's `dbt_docs_generate` task to turn green for the run you want to document. Then, from the repository root in PowerShell, run:

```powershell
python -m http.server 8081 --directory engineering/dbt/target
```

Keep that terminal open and visit <http://localhost:8081>. Capture the page with the dbt project/model list and lineage graph visible; expand a model if needed to show its description and upstream/downstream relationships. Stop the server with `Ctrl+C`. Do not use `file://` to open `index.html`, because the dbt docs site loads its manifest and catalog as web resources.

The submitted dbt docs screenshots now show the generated lineage graph and the `fct_trip` model page, including its incremental materialization, relation, model description, columns, and tests. They are useful evidence that the documentation site was generated and opened successfully.

![Generated dbt lineage graph](evidence/13_dbt_lineage_graph.png)

![dbt documentation page for fct_trip](evidence/14_dbt_model_documentation_fct_trip.png)

## 5–10. Six Superset dashboards

The supplied images show the dashboard titles and populated KPI/chart areas. Some show yellow warning icons, and the date filter is not demonstrated. Per the user's instruction, keep the dashboards as captured for now and handle visual fixes later; these remaining checks are follow-up work, not a request to recapture them now.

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

The supported October 2024 revenue-by-pickup-borough question, its textual result, and chart preview are captured in the first image. The two new captures show a multi-turn question about trips by pickup borough in October 2024 followed by “Now do the same for Queens”; the assistant retains the metric and month and narrows the borough to Queens. The assistant's Superset draft review action is also visible in the revenue answer image. The validated details are collapsed in these captures.

![Assistant answer with borough revenue chart and draft review action](evidence/16_assistant_grounded_answer_chart_draft.png)

![Assistant trips by pickup borough in October 2024](evidence/20_assistant_multiturn_borough_counts.png)

![Multi-turn follow-up narrowed to Queens](evidence/21_assistant_multiturn_queens_followup.png)

## 12. Assistant safeguard or unpublished draft

The assistant capture shows the created draft awaiting review, with an **Open dashboard** link and **Review and publish** action. The Superset capture confirms the resulting chart is in a dashboard marked **Draft**, not Published. Together they show creation and the unpublished review state; do not publish it during evidence capture unless the exam requires that action.

![Assistant draft awaiting review](evidence/16_assistant_grounded_answer_chart_draft.png)

![Unpublished AI dashboard draft](evidence/12_superset_ai_draft.png)

The following capture also demonstrates the assistant refusing a question outside the approved taxi analytics catalogue.

![Unsupported request refused](evidence/17_assistant_unsupported_request_refusal.png)

## 13. Metric reconciliation

The numerical reconciliation is recorded in [`metric_reconciliation_record.md`](metric_reconciliation_record.md): October 2024 TLC-reported revenue by pickup borough, with matching values across dbt/PostgreSQL, Superset SQL Lab, and the assistant. The new PostgreSQL and SQL Lab captures show the same seven borough rows and matching amounts; the assistant answer/chart is captured in section 11. Keep the metric (`total_revenue`), month (October 2024), grouping (pickup borough), and approved-data rule identical on all three surfaces.

![Reconciliation query results in PostgreSQL](evidence/22_reconciliation_postgres_psql.png)

![Same reconciliation query results in Superset SQL Lab](evidence/23_reconciliation_superset_sql_lab.png)

## Live demonstration

The exam also asks you to demonstrate an Airflow run, dbt lineage and quality-test response, a consistent metric across tools, a governed assistant result, an unpublished dashboard draft and an honest refusal. Record a short walkthrough or prepare a live walkthrough; a screenshot does not replace that demonstration.

**Recording or walkthrough reference:** _Still needed._

## Capture status

- [x] Full Compose project state captured; explicit health labels are not visible
- [x] Successful backfill and reference-data run captures attached
- [x] Conditional dbt skip after both inputs were unchanged
- [x] April 2025 `already_ingested` result and conditional dbt skip documented
- [x] Completed core dbt tests (59 passed, 0 warnings/errors)
- [x] Analytics publication succeeded (8 Analytics models)
- [x] dbt docs lineage and model documentation screenshots attached
- [x] Six dashboard captures attached; warning and date-filter checks remain
- [x] Assistant grounded answer and chart preview
- [x] Multi-turn assistant follow-up that changes a filter
- [x] Unsupported request refused; assistant and Superset draft review state shown
- [x] Metric reconciliation evidence across PostgreSQL, Superset SQL Lab, and assistant
- [ ] Live demonstration evidence
