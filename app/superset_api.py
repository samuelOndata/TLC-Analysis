import json
import json
import re
from uuid import uuid4

import httpx

from app.config import settings
from app.schemas import ReportSpec


VIZ_TYPES = {
    "line": "echarts_timeseries_line",
    "bar": "echarts_timeseries_bar",
    "pie": "pie",
    "table": "table",
    "number": "big_number_total",
}
AGGREGATE_METRICS = {
    "trips": "kpi_valid_trips",
    "total_revenue": "kpi_total_revenue",
    "valid_trip_rate": "kpi_valid_trip_rate",
}
AGGREGATE_DIMENSIONS = {
    "pickup_week": "period_start",
    "pickup_month": "period_start",
    "pickup_borough": "pickup_borough",
    "source_month": "source_month",
}


class SupersetApiError(RuntimeError):
    pass


class SupersetPublisher:
    def _configured(self) -> None:
        if not (settings.superset_username and settings.superset_password):
            raise SupersetApiError(
                "Set AI_SUPERSET_USERNAME and AI_SUPERSET_PASSWORD for the limited chart-builder account"
            )
        if settings.superset_dataset_id <= 0:
            raise SupersetApiError(
                "Set AI_SUPERSET_DATASET_ID to the registered analytics.agg_executive_pulse dataset id"
            )

    async def _session(self) -> tuple[httpx.AsyncClient, str]:
        self._configured()
        client = httpx.AsyncClient(base_url=settings.superset_url, timeout=20)
        login = await client.post(
            "/api/v1/security/login",
            json={
                "username": settings.superset_username,
                "password": settings.superset_password,
                "provider": "db",
                "refresh": True,
            },
        )
        if login.is_error:
            await client.aclose()
            raise SupersetApiError("Superset rejected the chart-builder login")
        token = login.json().get("access_token")
        if not token:
            await client.aclose()
            raise SupersetApiError("Superset did not return an API token")
        client.headers["Authorization"] = f"Bearer {token}"
        csrf = await client.get("/api/v1/security/csrf_token/")
        if csrf.is_error:
            await client.aclose()
            raise SupersetApiError("Could not obtain a Superset CSRF token")
        csrf_token = csrf.json().get("result")
        if not csrf_token:
            await client.aclose()
            raise SupersetApiError("Superset did not return a CSRF token")
        client.headers.update({"X-CSRFToken": csrf_token, "Referer": settings.superset_url})
        return client, csrf_token

    @staticmethod
    def _slug(title: str) -> str:
        normalized = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:45]
        return f"ai-{normalized or 'analysis'}-{uuid4().hex[:8]}"

    async def create_unpublished_draft(self, spec: ReportSpec, provenance: dict) -> dict:
        client, _ = await self._session()
        chart_id = None
        try:
            if spec.comparison != "none":
                raise SupersetApiError(
                    "Superset draft charts do not yet encode comparison-period calculations; use the report preview"
                )
            if len(spec.metrics) != 1 or spec.metrics[0] not in AGGREGATE_METRICS:
                raise SupersetApiError(
                    "Superset drafts currently support Trips, TLC-reported revenue, and valid-trip rate; other metrics remain in the chat preview"
                )
            if any(dimension not in AGGREGATE_DIMENSIONS for dimension in spec.dimensions):
                raise SupersetApiError(
                    "This dimension is not available in the approved dashboard aggregate; use the chat preview"
                )
            if spec.chart_type == "line" and (
                len(spec.dimensions) != 1
                or spec.dimensions[0] not in {"pickup_week", "pickup_month"}
            ):
                raise SupersetApiError("Superset line drafts require a weekly or monthly time dimension")
            if spec.chart_type == "pie" and spec.dimensions != ["pickup_borough"]:
                raise SupersetApiError("Superset pie drafts currently require pickup_borough")
            viz_type = VIZ_TYPES[spec.chart_type]
            dataset_id = settings.superset_dataset_id
            chart_metrics = [AGGREGATE_METRICS[spec.metrics[0]]]
            chart_dimensions = [AGGREGATE_DIMENSIONS[name] for name in spec.dimensions]
            period_grain = "week" if "pickup_week" in spec.dimensions else "month"
            categorical_bar = (
                spec.chart_type == "bar"
                and bool(chart_dimensions)
                and chart_dimensions[0] != "period_start"
            )
            time_dimension = "period_start" if categorical_bar else (
                chart_dimensions[0] if chart_dimensions and chart_dimensions[0] == "period_start" else None
            )
            current_period = provenance.get("current_period", {})
            start_date = spec.start_date.isoformat() if spec.start_date else current_period.get("start")
            end_date = spec.end_date.isoformat() if spec.end_date else current_period.get("end_inclusive")
            query_filters = []
            adhoc_filters = []
            query_filters.append({"col": "period_grain", "op": "==", "val": period_grain})
            adhoc_filters.append({
                "clause": "WHERE", "expressionType": "SIMPLE", "subject": "period_grain",
                "operator": "==", "comparator": period_grain, "isExtra": False, "isNew": False,
            })
            query_filters.append({"col": "approved_for_decisions", "op": "==", "val": True})
            adhoc_filters.append({
                "clause": "WHERE", "expressionType": "SIMPLE", "subject": "approved_for_decisions",
                "operator": "==", "comparator": True, "isExtra": False, "isNew": False,
            })
            for field, operator, value in (
                ("period_start", ">=", start_date),
                ("period_start", "<=", end_date),
            ):
                if value:
                    query_filters.append({"col": field, "op": operator, "val": value})
                    adhoc_filters.append({
                        "clause": "WHERE", "expressionType": "SIMPLE", "subject": field,
                        "operator": operator, "comparator": value, "isExtra": False, "isNew": False,
                    })
            form_data = {
                "datasource": f"{dataset_id}__table",
                "viz_type": viz_type,
                "time_range": "No filter",
                "row_limit": 100,
                "groupby": [] if chart_dimensions and chart_dimensions[0] == "period_start" else chart_dimensions,
                "metrics": chart_metrics,
                "adhoc_filters": adhoc_filters,
            }
            if spec.chart_type == "bar":
                # Superset's registered ECharts bar plugin is time-series based,
                # so categorical breakdowns need the aggregate's period column
                # as the x-axis and the requested category as the series.
                form_data["show_value"] = True
            if len(chart_metrics) == 1:
                form_data["metric"] = chart_metrics[0]
            if time_dimension:
                form_data["granularity_sqla"] = time_dimension
                form_data["time_grain_sqla"] = "P1W" if period_grain == "week" else "P1M"
            if spec.filters:
                form_data.setdefault("adhoc_filters", []).extend(
                    {
                        "clause": "WHERE",
                        "expressionType": "SIMPLE",
                        "subject": item.dimension,
                        "operator": "==",
                        "comparator": item.value,
                        "isExtra": False,
                        "isNew": False,
                    }
                    for item in spec.filters
                )
                query_filters.extend(
                    {"col": item.dimension, "op": "==", "val": item.value}
                    for item in spec.filters
                )
            if categorical_bar:
                orderby = [[chart_metrics[0], False]]
            else:
                order_column = chart_dimensions[0] if chart_dimensions else chart_metrics[0]
                orderby = [[order_column, bool(chart_dimensions)]]
            query_context = {
                "datasource": {"id": dataset_id, "type": "table"},
                "queries": [{
                    "columns": ([time_dimension] if time_dimension and time_dimension not in chart_dimensions else []) + chart_dimensions,
                    "metrics": chart_metrics,
                    "filters": query_filters,
                    "row_limit": 100,
                    "time_range": "No filter",
                    "orderby": orderby,
                }],
                "result_format": "json",
                "result_type": "full",
                "form_data": form_data,
            }
            chart_title = f"AI draft - {spec.title}"[:250]
            chart = await client.post(
                "/api/v1/chart/",
                json={
                    "slice_name": chart_title,
                    "viz_type": viz_type,
                    "datasource_id": dataset_id,
                    "datasource_type": "table",
                    "params": json.dumps(form_data),
                    "query_context": json.dumps(query_context),
                    "query_context_generation": True,
                    "description": "AI-generated chart draft; inspect the specification before publishing.",
                },
            )
            if chart.is_error:
                raise SupersetApiError(f"Superset could not create the chart draft ({chart.status_code})")
            chart_payload = chart.json()
            chart_result = chart_payload.get("result", chart_payload)
            chart_id = chart_result.get("id") or chart_payload.get("id")
            chart_uuid = chart_result.get("uuid")
            if chart_id and not chart_uuid:
                chart_detail = await client.get(f"/api/v1/chart/{chart_id}")
                if not chart_detail.is_error:
                    chart_result = chart_detail.json().get("result", {})
                    chart_uuid = chart_result.get("uuid")
            if not chart_id or not chart_uuid:
                raise SupersetApiError("Superset returned an incomplete chart record")

            root = "ROOT_ID"
            grid = "GRID_ID"
            row = "ROW_ID"
            chart_node = f"CHART-{chart_uuid}"
            title = f"AI draft - {spec.title}"[:500]
            position = {
                "DASHBOARD_VERSION_KEY": "v2",
                root: {"id": root, "type": "ROOT", "children": [grid]},
                grid: {"id": grid, "type": "GRID", "children": [row], "parents": [root]},
                "HEADER_ID": {
                    "id": "HEADER_ID",
                    "type": "HEADER",
                    "meta": {"text": title},
                },
                row: {
                    "id": row,
                    "type": "ROW",
                    "children": [chart_node],
                    "parents": [root, grid],
                    "meta": {"background": "BACKGROUND_TRANSPARENT"},
                },
                chart_node: {
                    "id": chart_node,
                    "type": "CHART",
                    "children": [],
                    "meta": {
                        "chartId": chart_id,
                        "uuid": chart_uuid,
                        "sliceName": chart_title,
                        "width": 12,
                        "height": 50,
                    },
                    "parents": [root, grid, row],
                },
            }
            dashboard = await client.post(
                "/api/v1/dashboard/",
                json={
                    "dashboard_title": title,
                    "slug": self._slug(spec.title),
                    "published": False,
                    "position_json": json.dumps(position),
                    "json_metadata": json.dumps(
                        {
                            "cross_filters_enabled": True,
                            "native_filter_configuration": [],
                        }
                    ),
                },
            )
            if dashboard.is_error:
                raise SupersetApiError(
                    f"Superset could not create the unpublished dashboard ({dashboard.status_code})"
                )
            dashboard_payload = dashboard.json()
            result = dashboard_payload.get("result", dashboard_payload)
            dashboard_id = result.get("id") or dashboard_payload.get("id")
            if not dashboard_id:
                raise SupersetApiError("Superset returned an incomplete dashboard record")
            chart_link = await client.put(
                f"/api/v1/chart/{chart_id}", json={"dashboards": [dashboard_id]}
            )
            if chart_link.is_error:
                raise SupersetApiError(
                    "Superset created the dashboard but could not attach the chart to it"
                )
            return {
                "chart_id": chart_id,
                "dashboard_id": dashboard_id,
                "dashboard_url": f"{settings.superset_public_url}/superset/dashboard/{dashboard_id}/",
                "published": False,
            }
        except httpx.HTTPError as exc:
            raise SupersetApiError("Superset is unavailable while creating the draft") from exc
        finally:
            await client.aclose()

    async def publish(self, dashboard_id: int) -> str:
        client, _ = await self._session()
        try:
            response = await client.put(
                f"/api/v1/dashboard/{dashboard_id}", json={"published": True}
            )
            if response.is_error:
                raise SupersetApiError(
                    f"Superset could not publish this dashboard ({response.status_code})"
                )
            result = response.json().get("result", {})
            if result.get("published") is False:
                raise SupersetApiError("Superset did not confirm publication")
            return f"{settings.superset_public_url}/superset/dashboard/{dashboard_id}/"
        except httpx.HTTPError as exc:
            raise SupersetApiError("Superset is unavailable while publishing") from exc
        finally:
            await client.aclose()
