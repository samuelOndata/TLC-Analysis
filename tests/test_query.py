from datetime import date
import pytest
from psycopg import sql

from app.query import AnalyticsQuery, RequestValidationError
from app.schemas import ReportSpec


def report_spec(*, metric="total_revenue", dimensions=None, comparison="none"):
    return ReportSpec(
        intent="aggregate",
        metrics=[metric],
        dimensions=dimensions or [],
        comparison=comparison,
        chart_type="bar" if dimensions else "number",
    )


def test_full_month_revenue_by_pickup_borough_uses_approved_aggregate():
    spec = report_spec(dimensions=["pickup_borough"])

    assert AnalyticsQuery._uses_executive_pulse(
        spec, date(2024, 10, 1), date(2025, 4, 1)
    )


def test_partial_month_revenue_does_not_use_monthly_aggregate():
    spec = report_spec(dimensions=["pickup_borough"])

    assert not AnalyticsQuery._uses_executive_pulse(
        spec, date(2024, 10, 2), date(2025, 4, 1)
    )


def test_comparison_does_not_use_aggregate_path_that_lacks_comparison_logic():
    spec = report_spec(dimensions=["pickup_borough"], comparison="previous_period")

    assert not AnalyticsQuery._uses_executive_pulse(
        spec, date(2024, 10, 1), date(2025, 4, 1)
    )


def test_other_revenue_dimensions_fall_back_instead_of_being_misrepresented():
    spec = report_spec(dimensions=["dropoff_borough"])

    assert not AnalyticsQuery._uses_executive_pulse(
        spec, date(2024, 10, 1), date(2025, 4, 1)
    )


def test_trips_by_week_remains_on_demand_aggregate():
    spec = report_spec(metric="trips", dimensions=["pickup_week"])

    assert AnalyticsQuery._uses_trip_aggregate(spec)


def test_conflicting_filters_fail_closed_before_query(monkeypatch):
    query = AnalyticsQuery()
    monkeypatch.setattr(
        query,
        "supported_range",
        lambda: {"start": date(2024, 10, 1), "end_exclusive": date(2025, 4, 1)},
    )
    spec = ReportSpec(
        intent="aggregate",
        metrics=["trips"],
        filters=[
            {"dimension": "pickup_borough", "value": "Manhattan"},
            {"dimension": "pickup_borough", "value": "Queens"},
        ],
        chart_type="number",
    )

    with pytest.raises(RequestValidationError, match="Conflicting filters"):
        query._validate(spec)


def test_filter_values_are_bound_parameters_not_sql_text(monkeypatch):
    injected_value = "Manhattan'; DROP TABLE x; --"
    spec = ReportSpec(
        intent="aggregate",
        metrics=["trips"],
        dimensions=["pickup_borough"],
        filters=[{"dimension": "pickup_borough", "value": injected_value}],
        chart_type="bar",
    )
    captured = {}

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def execute(self, query, params):
            captured["query"] = query
            captured["params"] = params

        def fetchall(self):
            return []

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def cursor(self):
            return FakeCursor()

    query = AnalyticsQuery()
    monkeypatch.setattr(query, "_connect", lambda: FakeConnection())
    query._run(spec, date(2024, 10, 1), date(2024, 10, 2))

    assert isinstance(captured["query"], sql.Composed)
    assert captured["params"] == [
        date(2024, 10, 1),
        date(2024, 10, 2),
        injected_value,
        100,
    ]
