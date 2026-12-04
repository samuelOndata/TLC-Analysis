# Submission evidence checklist

This file lists the screenshots and presentation evidence to add after the final live review. The locations below are intentionally blank; insert the corresponding images or paths when you capture them. Avoid screenshots containing passwords, tokens, personal account details, or unrelated desktop content.

## Screenshots to add

### 1. Docker Compose startup and health

Show the Compose services after a clean start, with service names and healthy/running states visible. Include enough of the terminal or Docker Desktop view to establish the application stack.

**Image:**



### 2. Airflow ingestion success

Show the successful reference-data or monthly-ingestion DAG and the relevant task states. Prefer evidence that identifies the target source month and row count.

**Image:**



### 3. Idempotent rerun or recoverable failure

Show either a repeated same-checksum ingestion being skipped without duplicate loading, or a recoverable failure followed by a successful retry. Include the relevant Airflow log details.

**Image:**



### 4. dbt quality gate and generated documentation

Show the completed core dbt test summary and the downstream Analytics publication state. If space allows, include the generated dbt docs site with model lineage visible. Do not use the interrupted April run as evidence of a passing gate; capture a completed run after the stack is stable.

**Image:**



### 5–10. Six Superset dashboards

Capture each dashboard after checking that the KPI cards and supporting charts render without errors, and that the date filter works. Keep the dashboard title visible.

| Dashboard | Screenshot |
|---|---|
| 01 Executive Pulse |  |
| 02 Demand Rhythm |  |
| 03 Geography and Route Opportunities |  |
| 04 Fare, Payment and Customer Signals |  |
| 05 Service Efficiency and Anomalies |  |
| 06 City and Airport Strategy |  |

### 11. Assistant grounded answer and follow-up

Show one supported question and its answer with metric/source provenance, then a multi-turn follow-up that reuses the requested measure and changes the intended filter.

**Image:**



### 12. Assistant safeguard

Show one unsupported or invalid request being refused without a warehouse result, or a chart/dashboard draft remaining unpublished pending review.

**Image:**



### 13. Metric reconciliation

Show the same approved metric, period, and filters in PostgreSQL/dbt, Superset, and the assistant. The expected values should match; the detailed text record is in [`metric_reconciliation_record.md`](metric_reconciliation_record.md).

**Image:**



## Live demonstration

**Recording or walkthrough reference:**



## Capture status

- [ ] Compose startup and health
- [ ] Airflow ingestion
- [ ] Idempotency or recovery
- [ ] dbt tests and publication
- [ ] Generated dbt docs
- [ ] Six dashboard screenshots
- [ ] Assistant grounded answer and follow-up
- [ ] Assistant safeguard or unpublished draft
- [ ] Metric reconciliation
- [ ] Live demonstration evidence
