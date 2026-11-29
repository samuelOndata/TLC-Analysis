"""DAG 3: daily production pipeline — one month per run, manual re-run possible."""
from dataclasses import asdict
from datetime import timedelta
import pendulum
import requests
from airflow.decorators import dag, task
from ingestion import config
from ingestion.pipeline import ingest_month
from common.callbacks import on_failure


@dag(
    dag_id="nyc_taxi_pipeline",
    schedule="0 6 * * *",
    start_date=pendulum.datetime(2024, 10, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    params={"year": None, "month": None},   # manual re-run override
    default_args={
        "retries": 3,
        "retry_delay": timedelta(minutes=5),
        "on_failure_callback": on_failure,
    },
    tags=["production"],
)
def pipeline():

    @task
    def resolve_target(params) -> dict:
        if params.get("year") and params.get("month"):
            return {"year": params["year"], "month": params["month"]}
        prev = pendulum.now().subtract(months=1)
        return {"year": prev.year, "month": prev.month}

    @task.short_circuit
    def check_source(target: dict) -> bool:
        url = config.build_source_url(target["year"], target["month"])
        try:
            r = requests.head(url, timeout=10, allow_redirects=True)
            return r.status_code == 200
        except Exception:
            return False

    @task
    def ingest(target: dict) -> dict:
        return asdict(ingest_month(target["year"], target["month"]))

    @task
    def dbt_run():
        # TODO Phase 3: replace with dbt run
        print("TODO Phase 3: dbt run --select +fct_trip+")

    @task
    def dbt_test():
        # TODO Phase 3: replace with dbt test
        print("TODO Phase 3: dbt test")

    @task
    def publish_gold():
        # TODO Phase 5: refresh analytics views
        print("TODO Phase 5: refresh analytics views for Superset")

    @task(trigger_rule="all_done")
    def notify(result: dict):
        print(f"Pipeline finished: status={result['status']} "
              f"rows={result.get('row_count')} drift={result.get('drift_detected')}")

    target = resolve_target()
    ok = check_source(target)
    result = ingest(target)
    ok >> result >> dbt_run() >> dbt_test() >> publish_gold() >> notify(result)


pipeline()