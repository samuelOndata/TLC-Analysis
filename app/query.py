from datetime import date, datetime, timedelta
from decimal import Decimal

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from app.catalogue import DIMENSIONS, METRICS, SOURCE_TABLE
from app.config import settings
from app.schemas import ReportSpec


class RequestValidationError(ValueError):
    pass


TRIP_AGGREGATE = "analytics.agg_demand_rhythm"
EXECUTIVE_PULSE = "analytics.agg_executive_pulse"
TRIP_AGGREGATE_DIMENSIONS = {
    "pickup_date": "t.pickup_date",
    "pickup_week": "date_trunc('week', t.pickup_date)::date",
    "pickup_day_of_week": "t.pickup_day_of_week",
    "pickup_is_weekend": "t.pickup_is_weekend",
    "pickup_hour": "t.pickup_hour",
    "pickup_service_period": "t.pickup_service_period",
    "pickup_borough": "t.pickup_borough",
}
EXECUTIVE_PULSE_DIMENSIONS = {
    "pickup_borough": "t.pickup_borough",
    "pickup_month": "t.period_start",
}


class AnalyticsQuery:
    def _connect(self):
        return psycopg.connect(
            host=settings.database_host,
            port=settings.database_port,
            dbname=settings.database_name,
            user=settings.database_user,
            password=settings.database_password,
            connect_timeout=5,
            options=f"-c statement_timeout={settings.statement_timeout_ms}",
            row_factory=dict_row,
        )

    def supported_range(self) -> dict[str, date]:
        query = """
            SELECT min(to_date(source_month || '-01', 'YYYY-MM-DD')) AS first_day,
                   max((to_date(source_month || '-01', 'YYYY-MM-DD')
                       + interval '1 month')::date) AS end_exclusive
            FROM analytics.agg_executive_pulse
            WHERE approved_for_decisions IS TRUE
        """
        with self._connect() as conn, conn.cursor() as cursor:
            cursor.execute(query)
            row = cursor.fetchone()
        if not row or row["first_day"] is None or row["end_exclusive"] is None:
            raise RuntimeError("No approved source months are currently available")
        return {"start": row["first_day"], "end_exclusive": row["end_exclusive"]}

    def _validate(self, spec: ReportSpec) -> tuple[date, date, date, date, dict[str, date]]:
        if spec.intent != "aggregate":
            raise RequestValidationError("Only aggregate requests can be queried")
        if not spec.metrics:
            raise RequestValidationError("Choose at least one approved metric")
        unknown_metrics = set(spec.metrics) - set(METRICS)
        if unknown_metrics:
            raise RequestValidationError("The plan contains an unknown metric")
        unknown_dimensions = set(spec.dimensions) - set(DIMENSIONS)
        if unknown_dimensions:
            raise RequestValidationError("The plan contains an unknown dimension")
        for metric_name in spec.metrics:
            if not set(spec.dimensions).issubset(METRICS[metric_name].dimensions):
                raise RequestValidationError(
                    f"One or more dimensions are not supported for {METRICS[metric_name].label}"
                )
        if len(spec.metrics) > 3 or len(spec.dimensions) > 3:
            raise RequestValidationError("Use at most three metrics and three dimensions")
        if spec.chart_type == "number" and (len(spec.metrics) != 1 or spec.dimensions):
            raise RequestValidationError("A number card needs one metric and no dimensions")
        if spec.chart_type == "pie" and (len(spec.metrics) != 1 or len(spec.dimensions) != 1):
            raise RequestValidationError("A pie chart needs exactly one metric and one dimension")
        if spec.chart_type == "line" and (
            not spec.dimensions or spec.dimensions[0] not in {"pickup_date", "pickup_week"}
        ):
            raise RequestValidationError(
                "A line chart needs pickup_date or pickup_week as its first dimension"
            )
        if spec.chart_type == "bar" and not spec.dimensions:
            raise RequestValidationError("A bar chart needs at least one dimension")
        if spec.comparison == "previous_period" and "pickup_month" in spec.dimensions:
            raise RequestValidationError(
                "Previous-period comparisons by pickup_month are not supported because that field is a text label"
            )
        filter_values: dict[str, str | int | bool] = {}
        for item in spec.filters:
            if item.dimension not in DIMENSIONS:
                raise RequestValidationError("The plan contains a filter on an unsupported dimension")
            if item.dimension not in spec.dimensions and any(
                item.dimension not in METRICS[name].dimensions for name in spec.metrics
            ):
                raise RequestValidationError("A filter is not supported for the selected metric")
            if (
                item.dimension in filter_values
                and filter_values[item.dimension] != item.value
            ):
                raise RequestValidationError(
                    f"Conflicting filters for {item.dimension.replace('_', ' ')}"
                )
            filter_values[item.dimension] = item.value

        available = self.supported_range()
        start = spec.start_date or available["start"]
        end_inclusive = spec.end_date or (available["end_exclusive"] - timedelta(days=1))
        if start > end_inclusive:
            raise RequestValidationError("The start date must be on or before the end date")
        end_exclusive = end_inclusive + timedelta(days=1)
        if start < available["start"] or end_exclusive > available["end_exclusive"]:
            raise RequestValidationError(
                "The requested dates are outside the approved data range "
                f"({available['start']} through {available['end_exclusive'] - timedelta(days=1)})"
            )
        duration = end_exclusive - start
        if (
            spec.comparison == "previous_period"
            and "pickup_week" in spec.dimensions
            and duration.days % 7 != 0
        ):
            raise RequestValidationError(
                "A previous-period comparison by pickup_week needs a date range with a whole number of weeks"
            )
        previous_start = start - duration
        previous_end = start
        if spec.comparison == "previous_period" and previous_start < available["start"]:
            raise RequestValidationError("There is not enough approved history for that comparison")
        return start, end_exclusive, previous_start, previous_end, available

    @staticmethod
    def _uses_trip_aggregate(spec: ReportSpec) -> bool:
        requested_dimensions = set(spec.dimensions) | {item.dimension for item in spec.filters}
        return (
            spec.metrics == ["trips"]
            and requested_dimensions.issubset(TRIP_AGGREGATE_DIMENSIONS)
        )

    @staticmethod
    def _uses_executive_pulse(
        spec: ReportSpec, start: date, end_exclusive: date
    ) -> bool:
        requested_dimensions = set(spec.dimensions) | {
            item.dimension for item in spec.filters
        }
        return (
            spec.metrics == ["total_revenue"]
            and requested_dimensions.issubset(EXECUTIVE_PULSE_DIMENSIONS)
            and all(item.dimension == "pickup_borough" for item in spec.filters)
            and start.day == 1
            and end_exclusive.day == 1
            and spec.comparison == "none"
        )

    def _run(self, spec: ReportSpec, start: date, end_exclusive: date) -> list[dict]:
        use_trip_aggregate = self._uses_trip_aggregate(spec)
        use_executive_pulse = self._uses_executive_pulse(spec, start, end_exclusive)
        if use_executive_pulse:
            relation = EXECUTIVE_PULSE
            dimension_sql = {
                name: sql.SQL(expression)
                for name, expression in EXECUTIVE_PULSE_DIMENSIONS.items()
            }
            metric_sql = {"total_revenue": sql.SQL("SUM(t.total_revenue_usd)")}
        elif use_trip_aggregate:
            relation = TRIP_AGGREGATE
            dimension_sql = {
                name: sql.SQL(expression)
                for name, expression in TRIP_AGGREGATE_DIMENSIONS.items()
            }
            metric_sql = {"trips": sql.SQL("SUM(t.valid_trips)")}
        else:
            relation = SOURCE_TABLE
            dimension_sql = {
                name: sql.SQL("t.{}").format(sql.Identifier(item.column))
                for name, item in DIMENSIONS.items()
            }
            metric_sql = {
                name: sql.SQL(METRICS[name].expression) for name in spec.metrics
            }

        selected = [
            sql.SQL("{} AS {}").format(dimension_sql[name], sql.Identifier(name))
            for name in spec.dimensions
        ]
        selected.extend(
            sql.SQL("({}) AS {}").format(metric_sql[name], sql.Identifier(name))
            for name in spec.metrics
        )
        if use_executive_pulse:
            where_parts = [
                sql.SQL("t.period_grain = 'month'"),
                sql.SQL("t.approved_for_decisions IS TRUE"),
                sql.SQL("t.period_start >= %s"),
                sql.SQL("t.period_start < %s"),
            ]
        else:
            where_parts = [
                sql.SQL("t.pickup_date >= %s"),
                sql.SQL("t.pickup_date < %s"),
            ]
        params: list[object] = [start, end_exclusive]
        for item in spec.filters:
            where_parts.append(sql.SQL("{} = %s").format(dimension_sql[item.dimension]))
            params.append(item.value)

        query = sql.SQL("SELECT {} FROM {} AS t WHERE {} ").format(
            sql.SQL(", ").join(selected),
            sql.SQL(relation),
            sql.SQL(" AND ").join(where_parts),
        )
        if spec.dimensions:
            query += sql.SQL(" GROUP BY {} ").format(
                sql.SQL(", ").join(dimension_sql[name] for name in spec.dimensions)
            )
        if (
            spec.chart_type in {"line", "bar"}
            and spec.dimensions
            and spec.dimensions[0] in {"pickup_date", "pickup_week"}
        ):
            order_clause = sql.SQL(" ORDER BY {} ASC NULLS LAST LIMIT %s").format(
                sql.Identifier(spec.dimensions[0])
            )
        else:
            order_clause = sql.SQL(" ORDER BY {} DESC NULLS LAST LIMIT %s").format(
                sql.Identifier(spec.metrics[0])
            )
        query += order_clause
        params.append(settings.query_row_limit)
        with self._connect() as conn, conn.cursor() as cursor:
            cursor.execute(query, params)
            return [self._json_row(row) for row in cursor.fetchall()]

    @staticmethod
    def _json_value(value):
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        if isinstance(value, Decimal):
            return float(value)
        return value

    @classmethod
    def _json_row(cls, row: dict) -> dict:
        return {key: cls._json_value(value) for key, value in row.items()}

    def execute(self, spec: ReportSpec) -> tuple[list[dict], dict]:
        start, end, previous_start, previous_end, available = self._validate(spec)
        current = self._run(spec, start, end)
        output = current
        period = {
            "start": start.isoformat(),
            "end_inclusive": (end - timedelta(days=1)).isoformat(),
        }
        comparison_period = None
        if spec.comparison == "previous_period":
            previous = self._run(spec, previous_start, previous_end)
            keys = spec.dimensions
            period_days = (end - start).days
            previous_by_key = {
                self._comparison_key(row, keys, period_days): row for row in previous
            }
            output = []
            for row in current:
                key = tuple(row.get(dim) for dim in keys)
                prior = previous_by_key.get(key, {})
                combined = dict(row)
                for metric in spec.metrics:
                    old = prior.get(metric)
                    combined[f"previous_{metric}"] = old
                    new = row.get(metric)
                    combined[f"change_pct_{metric}"] = (
                        ((new - old) / abs(old) * 100)
                        if isinstance(new, (int, float))
                        and isinstance(old, (int, float))
                        and old != 0
                        else None
                    )
                output.append(combined)
            comparison_period = {
                "start": previous_start.isoformat(),
                "end_inclusive": (previous_end - timedelta(days=1)).isoformat(),
            }
        provenance = {
            "source_model": (
                EXECUTIVE_PULSE
                if self._uses_executive_pulse(spec, start, end)
                else TRIP_AGGREGATE
                if self._uses_trip_aggregate(spec)
                else SOURCE_TABLE
            ),
            "approved_months_only": True,
            "available_period": {
                "start": available["start"].isoformat(),
                "end_exclusive": available["end_exclusive"].isoformat(),
            },
            "current_period": period,
            "comparison_period": comparison_period,
            "filters": [item.model_dump(mode="json") for item in spec.filters],
            "row_limit": settings.query_row_limit,
        }
        return output, provenance

    @staticmethod
    def _comparison_key(row: dict, dimensions: list[str], shift_days: int) -> tuple:
        """Shift prior date buckets forward so they align with current-period rows."""
        values = []
        for dimension in dimensions:
            value = row.get(dimension)
            if dimension in {"pickup_date", "pickup_week"} and isinstance(value, str):
                try:
                    value = (date.fromisoformat(value[:10]) + timedelta(days=shift_days)).isoformat()
                except ValueError:
                    pass
            values.append(value)
        return tuple(values)
