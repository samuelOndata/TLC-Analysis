"""DAG 2: one-shot backfill of 6 consecutive months (Oct 2024 → Mar 2025)."""
from dataclasses import asdict
import pendulum
from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator
from ingestion.pipeline import ingest_month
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

    @task(trigger_rule="all_done")
    def notify_summary(results: list[dict]):
        if not results:                               # ✅ FIX: Vérifie si vide
            print("No results to summarize — all upstream tasks may have failed.")
            return
        ingested = sum(1 for r in results if r["status"] == "ingested")
        skipped  = sum(1 for r in results if r["status"] == "skipped")
        failed   = sum(1 for r in results if r["status"] == "failed")
        drift    = sum(1 for r in results if r.get("drift_detected"))
        total_rows = sum((r.get("row_count") or 0) for r in results)
        print(
            f"Backfill summary: {ingested} ingested, {skipped} skipped, "
            f"{failed} failed, {drift} drift events, {total_rows:,} total rows"
        )
        for r in results:
            if r["status"] == "failed":
                print(f"  FAILED {r['year']}-{r['month']:02d}: {r['error']}")

    months = list_months()
    results = ingest_one.expand(target=months)

    results >> dbt_run >> dbt_test >> dbt_publish_analytics >> dbt_docs_generate
    dbt_docs_generate >> notify_summary(results)

backfill()
