"""Read-only smoke check across the running TLC project services and data path."""

import json
import os
import subprocess
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg
import pytest


ROOT = Path(__file__).resolve().parents[2]


def _project_env() -> dict[str, str]:
    """Read only the local Compose env values needed for authenticated checks."""
    values: dict[str, str] = {}
    env_path = ROOT / ".env"
    if not env_path.exists():
        pytest.fail("Copy .env.example to .env before running the project smoke test")
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _chart_query(params: dict) -> dict:
    metric = params.get("metrics") or params.get("metric") or []
    metrics = metric if isinstance(metric, list) else [metric]
    groupby = params.get("groupby") or []
    columns = (
        params.get("all_columns") or []
        if params.get("query_mode") == "raw"
        else groupby
    )
    filters = [
        {"col": item["subject"], "op": item["operator"], "val": item["comparator"]}
        for item in params.get("adhoc_filters", [])
        if item.get("subject") and item.get("operator") and "comparator" in item
    ]
    extras = {}
    if params.get("time_grain_sqla"):
        extras["time_grain_sqla"] = params["time_grain_sqla"]
    return {
        "granularity": params.get("granularity_sqla"),
        "granularity_sqla": params.get("granularity_sqla"),
        "time_range": params.get("time_range", "No filter"),
        "metrics": metrics,
        "columns": columns,
        "groupby": groupby,
        "filters": filters,
        "orderby": [],
        "row_limit": params.get("row_limit", 100),
        "order_desc": params.get("order_desc", True),
        "is_timeseries": "timeseries" in params.get("viz_type", ""),
        "extras": extras,
        "annotation_layers": [],
        "post_processing": [],
    }


@pytest.mark.e2e
@pytest.mark.skipif(
    os.getenv("PROJECT_E2E") != "1",
    reason="set PROJECT_E2E=1 with the full Docker Compose project running",
)
def test_full_project_smoke():
    """Verify orchestration, landing, warehouse, BI and chat without reloading data."""
    env = _project_env()
    with httpx.Client(timeout=30.0) as client:
        assert client.get("http://localhost:9000/minio/health/live").status_code == 200
        assert client.get("http://localhost:8080/health").status_code == 200
        assert client.get("http://localhost:8088/health").status_code == 200
        assert client.get("http://localhost:3000/").status_code == 200

        readiness = client.get("http://localhost:8000/ready")
        assert readiness.status_code == 200, readiness.text
        assert readiness.json()["status"] == "ready"

        # Check that the scheduled/backfill/reference DAGs are parsed by Airflow.
        dag_list = subprocess.run(
            [
                "docker",
                "compose",
                "exec",
                "-T",
                "airflow-scheduler",
                "airflow",
                "dags",
                "list",
                "--output",
                "json",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        dags = json.loads(dag_list.stdout)
        dag_ids = {item["dag_id"] for item in dags}
        assert {
            "nyc_taxi_backfill",
            "nyc_taxi_pipeline",
            "nyc_taxi_reference_data",
        }.issubset(dag_ids)

        # Confirm the landing stage contains a TLC object, not only a healthy
        # MinIO process. Credentials stay inside the Airflow container.
        landing_check = subprocess.run(
            [
                "docker",
                "compose",
                "exec",
                "-T",
                "airflow-scheduler",
                "python",
                "-c",
                (
                    "import os,boto3; "
                    "c=boto3.client('s3', "
                    "endpoint_url='http://'+os.environ['MINIO_ENDPOINT'], "
                    "aws_access_key_id=os.environ['MINIO_ROOT_USER'], "
                    "aws_secret_access_key=os.environ['MINIO_ROOT_PASSWORD'], "
                    "region_name='us-east-1'); "
                    "b=os.environ['MINIO_BUCKET_RAW']; "
                    "assert c.head_bucket(Bucket=b); "
                    "assert c.list_objects_v2(Bucket=b, Prefix='yellow/', MaxKeys=1) "
                    ".get('Contents'); print('TLC landing object found')"
                ),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        assert "TLC landing object found" in landing_check.stdout

        # Read-only role checks prove rows have flowed through the medallion and
        # that an approved monthly Analytics aggregate is available.
        with psycopg.connect(
            host="127.0.0.1",
            port=int(env.get("POSTGRES_PORT", "5432")),
            dbname=env.get("POSTGRES_DB", "warehouse"),
            user="transformer",
            password=env["TRANSFORMER_PASSWORD"],
            connect_timeout=10,
        ) as connection, connection.cursor() as cursor:
            for relation in (
                "bronze.yellow_trips",
                "bronze.ingestion_manifest",
                "silver.int_trips_validated",
                "gold.fct_trip",
                "analytics.certified_trips",
                "analytics.agg_executive_pulse",
            ):
                cursor.execute(f"SELECT EXISTS (SELECT 1 FROM {relation} LIMIT 1)")
                assert cursor.fetchone()[0], f"No rows found in {relation}"

        # Use the actual Superset warehouse connection and compare its result
        # with the AI API for the same approved monthly metric and filters.
        login = client.post(
            "http://localhost:8088/api/v1/security/login",
            json={
                "username": env["SUPERSET_ADMIN_USERNAME"],
                "password": env["SUPERSET_ADMIN_PASSWORD"],
                "provider": "db",
                "refresh": True,
            },
        )
        assert login.status_code == 200, login.text
        bearer = {"Authorization": f"Bearer {login.json()['access_token']}"}
        csrf = client.get(
            "http://localhost:8088/api/v1/security/csrf_token/",
            headers=bearer,
        )
        assert csrf.status_code == 200, csrf.text
        dashboards = client.get(
            "http://localhost:8088/api/v1/dashboard/?q=(page:0,page_size:100)",
            headers=bearer,
        )
        assert dashboards.status_code == 200, dashboards.text
        titles = {item["dashboard_title"] for item in dashboards.json()["result"]}
        expected_dashboards = {
            "01 Executive Pulse",
            "02 Demand Rhythm",
            "03 Geography and Route Opportunities",
            "04 Fare, Payment and Customer Signals",
            "05 Service Efficiency and Anomalies",
            "06 City and Airport Strategy",
        }
        assert expected_dashboards.issubset(titles)

        charts = client.get(
            "http://localhost:8088/api/v1/chart/?q=(page:0,page_size:100)",
            headers=bearer,
        )
        assert charts.status_code == 200, charts.text
        supported_viz_types = {
            "big_number_total",
            "echarts_timeseries_line",
            "pie",
            "table",
        }
        visual_charts = [
            item
            for item in charts.json()["result"]
            if not item["slice_name"].startswith("AI draft - ")
        ]
        assert len(visual_charts) >= 39
        for summary in visual_charts:
            assert summary["viz_type"] in supported_viz_types, (
                summary["slice_name"],
                summary["viz_type"],
            )

        # Query one KPI and one supporting visual from each dashboard. This
        # exercises every dashboard with bounded work while also checking that
        # the saved visualization types belong to this Superset installation.
        smoke_chart_names = {
            "Executive KPI - Valid Trips",
            "Valid Trips by Month",
            "Demand KPI - Valid Trips",
            "Trips by Pickup Hour",
            "Geography KPI - Valid Trips",
            "Top Pickup Zones by Trips",
            "Fare KPI - TLC Reported Revenue",
            "Reported Revenue by Month",
            "Service KPI - Source Rows",
            "Suspect and Invalid Trips by Month",
            "City KPI - Valid Trips",
            "Airport Trips by Month",
        }
        selected_charts = [
            item for item in visual_charts if item["slice_name"] in smoke_chart_names
        ]
        assert {item["slice_name"] for item in selected_charts} == smoke_chart_names
        for summary in selected_charts:
            chart_response = client.get(
                f"http://localhost:8088/api/v1/chart/{summary['id']}",
                headers=bearer,
            )
            assert chart_response.status_code == 200, chart_response.text
            chart = chart_response.json()["result"]
            form_data = json.loads(chart["params"] or "{}")
            context = {
                "datasource": {
                    "id": chart["datasource_id"],
                    "type": chart["datasource_type"],
                },
                "queries": [_chart_query(form_data)],
                "form_data": form_data,
                "result_type": "full",
                "result_format": "json",
                "force": False,
            }
            chart_data = client.post(
                "http://localhost:8088/api/v1/chart/data",
                headers={**bearer, "X-CSRFToken": csrf.json()["result"]},
                json=context,
            )
            assert chart_data.status_code == 200, (
                chart["slice_name"],
                chart_data.text,
            )
            chart_results = chart_data.json().get("result", [])
            assert chart_results and chart_results[0]["status"] == "success", (
                chart["slice_name"],
                chart_data.text,
            )

        databases = client.get(
            "http://localhost:8088/api/v1/database/?q=(page:0,page_size:100)",
            headers=bearer,
        )
        assert databases.status_code == 200, databases.text
        database = next(
            item
            for item in databases.json()["result"]
            if item["database_name"] == "NYC Taxi Warehouse (Analytics)"
        )
        sql = """
            select pickup_borough,
                   round(sum(total_revenue_usd)::numeric, 2) as total_revenue
            from analytics.agg_executive_pulse
            where period_grain = 'month'
              and approved_for_decisions is true
              and period_start >= date '2024-10-01'
              and period_start < date '2024-11-01'
            group by pickup_borough
            order by total_revenue desc
        """
        superset_result = client.post(
            "http://localhost:8088/api/v1/sqllab/execute/",
            headers={
                **bearer,
                "X-CSRFToken": csrf.json()["result"],
            },
            json={
                "client_id": uuid4().hex[:10],
                "database_id": database["id"],
                "sql": sql,
                "schema": "analytics",
                "runAsync": False,
                "expand_data": True,
                "queryLimit": 100,
            },
        )
        assert superset_result.status_code == 200, superset_result.text
        superset_body = superset_result.json()
        assert superset_body["status"] == "success", superset_body
        superset_rows = {
            row["pickup_borough"]: round(float(row["total_revenue"]), 2)
            for row in superset_body["data"]
        }

        answer = client.post(
            "http://localhost:8000/api/chat",
            json={
                "message": "What is TLC-reported revenue by pickup borough for October 2024?"
            },
            timeout=120.0,
        )
        assert answer.status_code == 200, answer.text
        body = answer.json()
        assert body["status"] == "complete"
        assert body["report_spec"]["start_date"] == "2024-10-01"
        assert body["report_spec"]["end_date"] == "2024-10-31"
        assert body["provenance"]["source_model"] == "analytics.agg_executive_pulse"
        ai_rows = {
            row["pickup_borough"]: round(float(row["total_revenue"]), 2)
            for row in body["rows"]
        }
        assert ai_rows == superset_rows
