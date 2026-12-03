"""DAG 1: load the taxi zone lookup (checksum-checked) and rebuild the zone dimensions."""

import pendulum
from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator
from ingestion.reference import ingest_zone_lookup
from common.callbacks import on_failure


@dag(
    dag_id="nyc_taxi_reference_data",
    schedule=None,                       # never scheduled; manual one-shot
    start_date=pendulum.datetime(2024, 10, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "on_failure_callback": on_failure},
    tags=["reference", "one-shot"],
)
def reference_data():

    @task
    def ingest_zones() -> dict:
        return ingest_zone_lookup()

    dbt_run_zones = BashOperator(
        task_id="dbt_run_zones",
        bash_command=(
            "cd /opt/airflow/dbt && dbt deps && "
            "dbt run  --select stg_taxi_zones dim_zone dim_pickup_zone dim_dropoff_zone && "
            "dbt test --select stg_taxi_zones dim_zone dim_pickup_zone dim_dropoff_zone "
            "--indirect-selection cautious"
        ),
    )

    @task(trigger_rule="all_done")
    def notify(result: dict):
        print(f"Reference data loaded: {result['rows']} zones, checksum={result['checksum'][:12]}")

    result = ingest_zones()
    result >> dbt_run_zones >> notify(result)


reference_data()