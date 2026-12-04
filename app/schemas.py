from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FilterSpec(StrictModel):
    dimension: str
    value: str | int | bool


class ReportSpec(StrictModel):
    intent: Literal["aggregate", "clarification", "unsupported"]
    title: str = Field(default="Taxi analysis", max_length=120)
    metrics: list[str] = Field(default_factory=list, max_length=3)
    dimensions: list[str] = Field(default_factory=list, max_length=3)
    filters: list[FilterSpec] = Field(default_factory=list, max_length=8)
    start_date: date | None = None
    end_date: date | None = None
    comparison: Literal["none", "previous_period"] = "none"
    chart_type: Literal["line", "bar", "pie", "table", "number"] = "table"
    message: str = Field(default="", max_length=500)


class ChatRequest(StrictModel):
    message: str = Field(min_length=2, max_length=2000)
    session_id: str | None = Field(default=None, max_length=80)
    reset: bool = False


class PublishRequest(StrictModel):
    confirmed: bool


class AnalysisResponse(StrictModel):
    session_id: str
    status: Literal["complete", "clarification", "unsupported"]
    answer: str
    report_spec: ReportSpec | None = None
    rows: list[dict] = Field(default_factory=list)
    provenance: dict = Field(default_factory=dict)
    metric_definitions: list[dict] = Field(default_factory=list)
    chart_preview: dict | None = None
