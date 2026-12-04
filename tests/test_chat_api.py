from datetime import date

from fastapi.testclient import TestClient

from app import main
from app.schemas import ReportSpec


def client():
    return TestClient(main.app)


def patch_supported_range(monkeypatch):
    monkeypatch.setattr(
        main.analytics,
        "supported_range",
        lambda: {"start": date(2024, 10, 1), "end_exclusive": date(2025, 4, 1)},
    )


def plan_spec(*, intent="aggregate", metrics=None, dimensions=None, filters=None, **updates):
    values = {
        "intent": intent,
        "metrics": ["trips"] if metrics is None else metrics,
        "dimensions": [] if dimensions is None else dimensions,
        "filters": filters or [],
        "chart_type": "bar" if dimensions else "number",
        **updates,
    }
    return ReportSpec(**values)


def test_greeting_is_helpful_and_skips_database_and_planner(monkeypatch):
    def fail_if_called():
        raise AssertionError("A greeting should not query the warehouse")

    async def fail_planner(*_args, **_kwargs):
        raise AssertionError("A greeting should not invoke the LLM")

    monkeypatch.setattr(main.analytics, "supported_range", fail_if_called)
    monkeypatch.setattr(main, "plan_request", fail_planner)

    response = client().post("/api/chat", json={"message": "hi"})

    assert response.status_code == 200
    body = response.json()
    assert body["report_spec"] is None
    assert "approved NYC Yellow Taxi data" in body["answer"]


def test_query_failure_returns_safe_error_and_logs_detail(monkeypatch, caplog):
    patch_supported_range(monkeypatch)

    async def plan(*_args, **_kwargs):
        return plan_spec()

    def fail_query(_spec):
        raise RuntimeError("internal database detail")

    monkeypatch.setattr(main, "plan_request", plan)
    monkeypatch.setattr(main.analytics, "execute", fail_query)

    with caplog.at_level("ERROR"):
        response = client().post("/api/chat", json={"message": "How many valid trips?"})

    assert response.status_code == 503
    assert response.json()["detail"] == "The approved metric query could not be completed"
    assert "internal database detail" not in response.text
    assert "Approved metric query failed" in caplog.text


def test_unknown_metric_is_rejected_as_unsupported_not_a_server_error(monkeypatch):
    patch_supported_range(monkeypatch)

    async def plan(*_args, **_kwargs):
        return ReportSpec(
            intent="aggregate",
            metrics=["unknown_metric"],
            chart_type="number",
        )

    monkeypatch.setattr(main, "plan_request", plan)

    response = client().post("/api/chat", json={"message": "Show an unknown metric"})

    assert response.status_code == 200
    assert response.json()["status"] == "unsupported"
    assert response.json()["answer"] == "The plan contains an unknown metric"


def test_normal_trip_question_returns_provenance_and_preview(monkeypatch):
    patch_supported_range(monkeypatch)

    async def plan(*_args, **_kwargs):
        return plan_spec()

    def execute(_spec):
        return ([{"trips": 123}], {"source_model": "analytics.agg_demand_rhythm"})

    async def explain(*_args, **_kwargs):
        return "There were 123 valid trips."

    monkeypatch.setattr(main, "plan_request", plan)
    monkeypatch.setattr(main.analytics, "execute", execute)
    monkeypatch.setattr(main, "explain_results", explain)

    response = client().post("/api/chat", json={"message": "How many valid trips?"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "complete"
    assert body["rows"] == [{"trips": 123}]
    assert body["provenance"]["source_model"] == "analytics.agg_demand_rhythm"
    assert body["chart_preview"]["chart_type"] == "number"


def test_ambiguous_request_returns_clarification_without_query(monkeypatch):
    patch_supported_range(monkeypatch)

    async def plan(*_args, **_kwargs):
        return plan_spec(intent="clarification", metrics=[], message="Which measure do you mean?")

    def fail_query(_spec):
        raise AssertionError("Clarification must not run a query")

    monkeypatch.setattr(main, "plan_request", plan)
    monkeypatch.setattr(main.analytics, "execute", fail_query)

    response = client().post("/api/chat", json={"message": "Show me how things are doing"})

    assert response.status_code == 200
    assert response.json()["status"] == "clarification"
    assert response.json()["answer"] == "Which measure do you mean?"


def test_unsupported_request_never_executes_query(monkeypatch):
    patch_supported_range(monkeypatch)

    async def plan(*_args, **_kwargs):
        return plan_spec(intent="unsupported", metrics=[], message="Driver earnings are not available.")

    def fail_query(_spec):
        raise AssertionError("Unsupported requests must not run a query")

    monkeypatch.setattr(main, "plan_request", plan)
    monkeypatch.setattr(main.analytics, "execute", fail_query)

    response = client().post("/api/chat", json={"message": "What did each driver earn?"})

    assert response.status_code == 200
    assert response.json()["status"] == "unsupported"
    assert response.json()["answer"] == "Driver earnings are not available."


def test_out_of_range_dates_are_rejected_before_database_query(monkeypatch):
    patch_supported_range(monkeypatch)

    async def plan(*_args, **_kwargs):
        return plan_spec(start_date=date(2020, 1, 1), end_date=date(2020, 1, 31))

    monkeypatch.setattr(main, "plan_request", plan)

    response = client().post("/api/chat", json={"message": "How many trips in January 2020?"})

    assert response.status_code == 200
    assert response.json()["status"] == "unsupported"
    assert "outside the approved data range" in response.json()["answer"]


def test_conflicting_filters_are_rejected_without_query(monkeypatch):
    patch_supported_range(monkeypatch)

    async def plan(*_args, **_kwargs):
        return plan_spec(
            metrics=["trips"],
            filters=[
                {"dimension": "pickup_borough", "value": "Manhattan"},
                {"dimension": "pickup_borough", "value": "Queens"},
            ],
        )

    def fail_database():
        raise AssertionError("Conflicting filters must fail before opening PostgreSQL")

    monkeypatch.setattr(main, "plan_request", plan)
    monkeypatch.setattr(main.analytics, "_connect", fail_database)

    response = client().post("/api/chat", json={"message": "Manhattan and Queens trips"})

    assert response.status_code == 200
    assert response.json()["status"] == "unsupported"
    assert "Conflicting filters" in response.json()["answer"]


def test_model_failure_returns_safe_service_error(monkeypatch):
    patch_supported_range(monkeypatch)

    async def fail_model(*_args, **_kwargs):
        raise main.PlannerError("private Ollama connection detail")

    monkeypatch.setattr(main, "plan_request", fail_model)

    response = client().post("/api/chat", json={"message": "How many valid trips?"})

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "The local language model is unavailable or returned invalid structured output"
    )
    assert "private Ollama connection detail" not in response.text


def test_empty_result_is_returned_as_a_complete_no_rows_preview(monkeypatch):
    patch_supported_range(monkeypatch)

    async def plan(*_args, **_kwargs):
        return plan_spec()

    def execute(_spec):
        return ([], {"source_model": "analytics.agg_demand_rhythm"})

    async def explain(_question, _spec, rows, _provenance):
        assert rows == []
        return "The approved dataset returned no rows for these filters and dates."

    monkeypatch.setattr(main, "plan_request", plan)
    monkeypatch.setattr(main.analytics, "execute", execute)
    monkeypatch.setattr(main, "explain_results", explain)

    response = client().post("/api/chat", json={"message": "Show valid trips for a quiet day"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "complete"
    assert body["rows"] == []
    assert "no rows" in body["answer"]
    assert body["chart_preview"]["rows"] == []


def test_dashboard_request_stages_unpublished_and_requires_confirmation(monkeypatch):
    spec = plan_spec(metrics=["total_revenue"], dimensions=["pickup_borough"])
    draft = main.draft_store.create(spec, [], {"source_model": "analytics.agg_executive_pulse"})
    calls = {"created": 0, "published": 0}

    async def create_unpublished(_spec, _provenance):
        calls["created"] += 1
        return {
            "chart_id": 91,
            "dashboard_id": 92,
            "dashboard_url": "http://localhost:8088/dashboard/92/",
            "published": False,
        }

    async def publish(_dashboard_id):
        calls["published"] += 1
        return "http://localhost:8088/dashboard/92/"

    monkeypatch.setattr(main.publisher, "create_unpublished_draft", create_unpublished)
    monkeypatch.setattr(main.publisher, "publish", publish)

    staged = client().post(f"/api/drafts/{draft.draft_id}/superset")
    denied = client().post(
        f"/api/drafts/{draft.draft_id}/publish", json={"confirmed": False}
    )

    assert staged.status_code == 200
    assert staged.json()["published"] is False
    assert denied.status_code == 409
    assert calls == {"created": 1, "published": 0}
