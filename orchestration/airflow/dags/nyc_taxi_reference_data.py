"""DAG 1: load static reference data (taxi_zone_lookup). One-shot, manual trigger."""

import pendulum
from airflow.decorators import dag, task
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

    @task
    def dbt_run_zones():
        # TODO Phase 3: replace with dbt run for dim_pickup_zone / dim_dropoff_zone
        print("TODO Phase 3: dbt run --select dim_pickup_zone dim_dropoff_zone")

    @task(trigger_rule="all_done")
    def notify(result: dict):
        print(f"Reference data loaded: {result['rows']} zones, checksum={result['checksum'][:12]}")

    result = ingest_zones()
    result >> dbt_run_zones() >> notify(result)


reference_data()