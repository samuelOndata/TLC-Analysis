import os

import httpx
import pytest


@pytest.mark.e2e
@pytest.mark.skipif(os.getenv("AI_E2E") != "1", reason="set AI_E2E=1 to use the running stack")
def test_revenue_by_borough_returns_approved_chart_data():
    base_url = os.getenv("AI_API_BASE_URL", "http://localhost:8000").rstrip("/")
    response = httpx.post(
        f"{base_url}/api/chat",
        json={"message": "Which borough drives the most revenue?"},
        timeout=120,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "complete"
    assert body["report_spec"]["metrics"] == ["total_revenue"]
    assert body["report_spec"]["dimensions"] == ["pickup_borough"]
    assert body["report_spec"]["chart_type"] == "bar"
    assert body["provenance"]["source_model"] == "analytics.agg_executive_pulse"
    assert body["provenance"]["approved_months_only"] is True
    assert body["rows"]


@pytest.mark.e2e
@pytest.mark.skipif(os.getenv("AI_E2E") != "1", reason="set AI_E2E=1 to use the running stack")
def test_explicit_month_is_preserved_in_live_revenue_request():
    base_url = os.getenv("AI_API_BASE_URL", "http://localhost:8000").rstrip("/")
    response = httpx.post(
        f"{base_url}/api/chat",
        json={"message": "What is TLC-reported revenue by pickup borough for October 2024?"},
        timeout=120,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "complete"
    assert body["report_spec"]["metrics"] == ["total_revenue"]
    assert body["report_spec"]["dimensions"] == ["pickup_borough"]
    assert body["report_spec"]["start_date"] == "2024-10-01"
    assert body["report_spec"]["end_date"] == "2024-10-31"
    assert body["provenance"]["source_model"] == "analytics.agg_executive_pulse"
    assert body["provenance"]["current_period"] == {
        "start": "2024-10-01",
        "end_inclusive": "2024-10-31",
    }
    assert body["rows"]
