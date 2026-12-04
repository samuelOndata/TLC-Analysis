import pytest

from ingestion.pipeline_policy import backfill_dbt_task_id, dbt_refresh_task_id


@pytest.mark.parametrize(
    ("month_status", "zone_status", "expected"),
    [
        ("ingested", "skipped", "dbt_run_month"),
        ("skipped", "loaded", "dbt_run_month"),
        ("ingested", "loaded", "dbt_run_month"),
        ("skipped", "skipped", "dbt_not_needed"),
    ],
)
def test_dbt_runs_only_when_month_or_zone_data_changed(
    month_status, zone_status, expected
):
    assert dbt_refresh_task_id(
        {"status": month_status}, {"status": zone_status}
    ) == expected


def test_unexpected_ingestion_status_fails_closed():
    with pytest.raises(ValueError, match="Unexpected monthly ingestion status"):
        dbt_refresh_task_id({"status": "failed"}, {"status": "skipped"})


def test_unexpected_zone_status_fails_closed():
    with pytest.raises(ValueError, match="Unexpected zone lookup status"):
        dbt_refresh_task_id({"status": "skipped"}, {"status": "failed"})


@pytest.mark.parametrize(
    ("results", "expected"),
    [
        ([{"status": "skipped"}] * 6, "dbt_not_needed"),
        ([{"status": "skipped"}] * 5 + [{"status": "ingested"}], "dbt_run_core"),
        ([{"status": "skipped"}] * 5 + [{"status": "skipped", "drift_detected": True}], "dbt_run_core"),
        ([{"status": "skipped"}] * 5 + [{"status": "failed"}], "dbt_not_needed"),
    ],
)
def test_backfill_refreshes_dbt_only_when_an_input_changed(results, expected):
    assert backfill_dbt_task_id(results) == expected
