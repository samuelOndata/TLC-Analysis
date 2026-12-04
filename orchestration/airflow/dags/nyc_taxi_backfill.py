"""DAG 2: one-shot backfill of 6 consecutive months (Oct 2024 → Mar 2025)."""
from dataclasses import asdict
import pendulum
from airflow.decorators import dag, task
from airflow.exceptions import AirflowException
from airflow.operators.bash import BashOperator
from airflow.operators.empty import EmptyOperator
from ingestion.pipeline import ingest_month
from ingestion.pipeline_policy import backfill_dbt_task_id
from common.callbacks import on_failure

BACKFILL_MONTHS = [
    (2024, 10), (2024, 11), (2024, 12),
    (2025, 1),  (2025, 2),  (2025, 3),
]

# month ingestion dag; ran once manually
@dag(
    dag_id="nyc_taxi_backfill",
    schedule=None,                       # never scheduled; manual one-shot
    start_date=pendulum.datetime(2024, 10, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    max_active_tasks=1,                  # keep warehouse writes sequential
    default_args={"retries": 2, "on_failure_callback": on_failure},
    tags=["backfill", "one-shot"],
)

def backfill():

    @task
    def list_months() -> list[dict]:
        return [{"year": y, "month": m} for y, m in BACKFILL_MONTHS]

    @task
    def ingest_one(target: dict) -> dict:
        result = ingest_month(target["year"], target["month"])
        return asdict(result)

    @task.branch
    def route_dbt(results: list[dict]) -> str:
        next_task = backfill_dbt_task_id(results)
        if next_task == "dbt_not_needed":
            print("No new or changed backfill inputs; skipping dbt refresh.")
        else:
            print("At least one backfill month changed; running dbt refresh and quality gate.")
        return next_task

    dbt_run = BashOperator(
        task_id="dbt_run_core",
        bash_command=(
            "cd /opt/airflow/dbt && dbt deps && dbt seed && "
            "dbt run --exclude tag:analytics"
        ),
        trigger_rule="none_failed",
        retries=0,
    )
    dbt_test = BashOperator(
        task_id="dbt_test_core",
        bash_command="cd /opt/airflow/dbt && dbt test --exclude tag:analytics",
        trigger_rule="none_failed",
        retries=0,
    )
    dbt_publish_analytics = BashOperator(
        task_id="dbt_publish_analytics",
        bash_command="cd /opt/airflow/dbt && dbt run --select tag:analytics",
        retries=0,
    )
    dbt_docs_generate = BashOperator(
        task_id="dbt_docs_generate",
        bash_command=(
            "cd /opt/airflow/dbt && "
            "dbt docs generate --profiles-dir /opt/airflow/dbt"
        ),
        retries=0,
    )
    dbt_not_needed = EmptyOperator(task_id="dbt_not_needed")

    @task(trigger_rule="all_done")
    def notify_summary(results: list[dict]):
        if not results:                               # ✅ FIX: Vérifie si vide
            print("No results to summarize — all upstream tasks may have failed.")
            raise AirflowException("No ingestion results were available for the backfill.")
        available = [result for result in results if result is not None]
        missing = len(results) - len(available)
        ingested = sum(1 for r in available if r.get("status") == "ingested")
        skipped  = sum(1 for r in available if r.get("status") == "skipped")
        failed   = sum(1 for r in available if r.get("status") == "failed")
        drift    = sum(1 for r in available if r.get("drift_detected"))
        total_rows = sum((r.get("row_count") or 0) for r in available)
        print(
            f"Backfill summary: {ingested} ingested, {skipped} skipped, "
            f"{failed} failed, {missing} unavailable, {drift} drift events, "
            f"{total_rows:,} total rows"
        )
        for r in available:
            if r.get("status") == "failed":
                print(f"  FAILED {r.get('year')}-{r.get('month')}: {r.get('error')}")
        if failed or missing:
            raise AirflowException("Backfill ingestion failed or returned incomplete results.")

    months = list_months()
    results = ingest_one.expand(target=months)
    dbt_route = route_dbt(results)

    results >> dbt_route
    dbt_route >> [dbt_run, dbt_not_needed]
    dbt_run >> dbt_test >> dbt_publish_analytics >> dbt_docs_generate
    [dbt_docs_generate, dbt_not_needed] >> notify_summary(results)

backfill()
