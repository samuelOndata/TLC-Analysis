"""DAG 3: monthly pipeline — one month per run, safe manual re-run via params."""
from dataclasses import asdict
from datetime import timedelta
import pendulum
import requests
from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator
from ingestion import config
from ingestion.pipeline import ingest_month
from ingestion.reference import ingest_zone_lookup
from common.callbacks import on_failure


@dag(
    dag_id="nyc_taxi_pipeline",
    schedule="0 6 5 * *",                # monthly, 5th at 06:00 UTC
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

    @task(retries=6, retry_delay=timedelta(hours=12))
    def check_source(target: dict):
        url = config.build_source_url(target["year"], target["month"])
        r = requests.head(url, timeout=10, allow_redirects=True)
        if r.status_code != 200:         # file not published yet: fail, retry in 12 h
            raise RuntimeError(f"Source file not available yet ({r.status_code}): {url}")

    @task(execution_timeout=timedelta(hours=1))
    def ingest(target: dict) -> dict:
        res = asdict(ingest_month(target["year"], target["month"]))
        if res["status"] == "failed":
            raise RuntimeError(res.get("error") or "ingestion failed")
        return res

    @task
    def refresh_zones() -> dict:
        return ingest_zone_lookup()

    dbt_run = BashOperator(
        task_id="dbt_run_month",
        bash_command=("cd /opt/airflow/dbt && dbt deps && dbt seed && "
                      "dbt run --exclude tag:analytics"),
        execution_timeout=timedelta(hours=1),
        retries=0,
    )
    dbt_test = BashOperator(
        task_id="dbt_test_month",
        bash_command=("cd /opt/airflow/dbt && dbt source freshness && "
                      "dbt test --exclude tag:analytics"),
        retries=0,
    )
    publish_analytics = BashOperator(    # runs only if the tests above passed
        task_id="publish_analytics",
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
    def notify(result: dict):
        print(f"Pipeline finished: status={result['status']} "
              f"rows={result.get('row_count')} drift={result.get('drift_detected')}")

    target = resolve_target()
    ok = check_source(target)
    result = ingest(target)
    zones = refresh_zones()
    ok >> result
    [result, zones] >> dbt_run >> dbt_test >> publish_analytics
    publish_analytics >> dbt_docs_generate >> notify(result)


pipeline()
