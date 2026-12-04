"""DAG 3: monthly pipeline — one month per run, safe manual re-run via params."""
from dataclasses import asdict
from datetime import timedelta
import pendulum
import requests
from airflow.decorators import dag, task
from airflow.exceptions import AirflowException
from airflow.operators.bash import BashOperator
from airflow.operators.empty import EmptyOperator
from airflow.operators.python import get_current_context
from airflow.utils.types import DagRunType
from ingestion import config
from ingestion.pipeline import ingest_month
from ingestion.pipeline_policy import dbt_refresh_task_id
from ingestion.reference import ingest_zone_lookup
from common.callbacks import on_failure


@dag(
    dag_id="nyc_taxi_pipeline",
    schedule="0 6 5 * *",                # monthly, 5th at 06:00 UTC
    start_date=pendulum.datetime(2024, 10, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    max_active_tasks=1,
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
        requested_year = params.get("year")
        requested_month = params.get("month")
        if requested_year not in (None, "") or requested_month not in (None, ""):
            if requested_year in (None, "") or requested_month in (None, ""):
                raise ValueError("Set both year and month for a manual backfill.")
            try:
                year = int(requested_year)
                month = int(requested_month)
            except (TypeError, ValueError) as exc:
                raise ValueError("year and month must be integers.") from exc
            if not 1 <= month <= 12:
                raise ValueError("month must be between 1 and 12.")
            return {"year": year, "month": month}

        context = get_current_context()
        dag_run = context["dag_run"]
        if dag_run.run_type == DagRunType.SCHEDULED:
            # The schedule's data interval start identifies the month to ingest.
            # It stays fixed across retries, unlike pendulum.now().
            target_period = context["data_interval_start"]
        else:
            # For a manual trigger without overrides, default to the previous month.
            target_period = context["logical_date"].subtract(months=1)
        return {"year": target_period.year, "month": target_period.month}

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

    @task.branch
    def route_dbt(month_result: dict, zone_result: dict) -> str:
        next_task = dbt_refresh_task_id(month_result, zone_result)
        if next_task == "dbt_not_needed":
            print("Monthly file and zone lookup are unchanged; skipping dbt refresh.")
        else:
            print("Monthly file or zone lookup changed; running dbt refresh and quality gate.")
        return next_task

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

    dbt_not_needed = EmptyOperator(task_id="dbt_not_needed")

    @task(trigger_rule="all_done", retries=0)
    def notify(result: dict | None, zone_result: dict | None):
        if result is None or zone_result is None:
            print("Pipeline produced no complete ingestion result; inspect upstream task failures.")
            raise AirflowException("No complete ingestion result was produced by the pipeline.")
        dbt_task = dbt_refresh_task_id(result, zone_result)
        dbt_status = "skipped (inputs unchanged)" if dbt_task == "dbt_not_needed" else "refresh required"
        print(
            f"Pipeline inputs: month={result['status']} rows={result.get('row_count')} "
            f"drift={result.get('drift_detected')}; zones={zone_result['status']}; dbt={dbt_status}"
        )

    target = resolve_target()
    ok = check_source(target)
    result = ingest(target)
    zones = refresh_zones()
    ok >> result
    dbt_route = route_dbt(result, zones)
    dbt_route >> [dbt_run, dbt_not_needed]
    dbt_run >> dbt_test >> publish_analytics >> dbt_docs_generate
    [dbt_docs_generate, dbt_not_needed] >> notify(result, zones)


pipeline()
