"""Small, deterministic policies for scheduling downstream warehouse work."""

from collections.abc import Mapping


def dbt_refresh_task_id(month_result: Mapping, zone_result: Mapping) -> str:
    """Select dbt only when monthly or reference-zone input data changed."""
    month_status = month_result.get("status")
    zone_status = zone_result.get("status")

    if month_status not in {"ingested", "skipped"}:
        raise ValueError(f"Unexpected monthly ingestion status: {month_status!r}")
    if zone_status not in {"loaded", "skipped"}:
        raise ValueError(f"Unexpected zone lookup status: {zone_status!r}")

    if month_status == "ingested" or zone_status == "loaded":
        return "dbt_run_month"
    return "dbt_not_needed"


def backfill_dbt_task_id(month_results: list[Mapping]) -> str:
    """Refresh dbt for a backfill only when at least one input month changed."""
    if not month_results:
        raise ValueError("Backfill produced no monthly ingestion results.")

    statuses = [result.get("status") for result in month_results]
    unexpected = set(statuses) - {"ingested", "skipped", "failed"}
    if unexpected:
        raise ValueError(f"Unexpected backfill ingestion statuses: {sorted(unexpected)!r}")

    # A partial or failed backfill must never publish a refreshed analytics layer.
    if "failed" in statuses:
        return "dbt_not_needed"
    if any(
        result.get("status") == "ingested" or result.get("drift_detected")
        for result in month_results
    ):
        return "dbt_run_core"
    return "dbt_not_needed"
