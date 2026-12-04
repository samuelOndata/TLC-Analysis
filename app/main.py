from datetime import date, timedelta
import time
import re
import logging
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from starlette.concurrency import run_in_threadpool

from app.catalogue import DIMENSIONS, METRICS, SOURCE_TABLE
from app.config import settings
from app.drafts import DraftStore
from app.planner import PlannerError, explain_results, plan_request
from app.query import AnalyticsQuery, RequestValidationError
from app.schemas import AnalysisResponse, ChatRequest, PublishRequest
from app.superset_api import SupersetApiError, SupersetPublisher


app = FastAPI(
    title="NYC Taxi Insight Hub AI",
    version="0.1.0",
    description="A governed natural-language interface over approved NYC taxi metrics.",
)

analytics = AnalyticsQuery()
draft_store = DraftStore()
publisher = SupersetPublisher()
sessions: dict[str, dict] = {}
SESSION_TTL_SECONDS = 60 * 60
logger = logging.getLogger(__name__)
SOCIAL_GREETING = re.compile(
    r"\s*(?:hi|hello|hey|good\s+(?:morning|afternoon|evening)|how\s+are\s+you(?:\s+doing)?|thanks|thank\s+you)(?:\s+there)?\s*[!.?,]*\s*",
    re.IGNORECASE,
)


@app.get("/", include_in_schema=False)
def index():
    return {"service": "NYC Taxi Insight Hub API", "docs": "/docs", "health": "/health"}


@app.get("/health")
def health():
    return {"status": "ok", "service": "ai-app", "llm_model": settings.llm_model}


@app.get("/ready")
async def ready():
    try:
        supported = await run_in_threadpool(analytics.supported_range)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="The approved analytics dataset is unavailable") from exc
    return {
        "status": "ready",
        "source_model": SOURCE_TABLE,
        "approved_period": {
            "start": supported["start"].isoformat(),
            "end_exclusive": supported["end_exclusive"].isoformat(),
        },
        "llm_model": settings.llm_model,
    }


def _metric_definitions(metric_names: list[str]) -> list[dict]:
    return [
        {
            "name": name,
            "label": METRICS[name].label,
            "description": METRICS[name].description,
            "caveats": list(METRICS[name].caveats),
        }
        for name in metric_names
    ]


def _preview(draft_id: str, spec, rows: list[dict], provenance: dict) -> dict:
    return {
        "draft_id": draft_id,
        "title": spec.title,
        "chart_type": spec.chart_type,
        "dimensions": spec.dimensions,
        "metrics": spec.metrics,
        "rows": rows[:100],
        "provenance": provenance,
        "publication_state": "preview_only",
        "requires_explicit_confirmation": True,
    }


@app.post("/api/chat", response_model=AnalysisResponse)
async def chat(payload: ChatRequest):
    session_id = payload.session_id or str(uuid4())
    now = time.time()
    if SOCIAL_GREETING.fullmatch(payload.message):
        state = sessions.get(session_id)
        previous = None if payload.reset or state is None else state.get("last_spec")
        sessions[session_id] = {"updated_at": now, "last_spec": previous}
        return AnalysisResponse(
            session_id=session_id,
            status="unsupported",
            answer=(
                "Hi! I can help analyze approved NYC Yellow Taxi data. "
                "Try asking about trips, TLC-reported revenue, fares, tips, "
                "or airport activity by borough, date, or payment type."
            ),
            provenance={"planner_model": settings.llm_model},
        )
    state = sessions.get(session_id)
    if state and now - state["updated_at"] > SESSION_TTL_SECONDS:
        state = None
    previous = None if payload.reset or state is None else state.get("last_spec")
    try:
        supported = await run_in_threadpool(analytics.supported_range)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="The approved analytics dataset is unavailable") from exc
    data_range = {
        "start": supported["start"].isoformat(),
        "end_inclusive": (supported["end_exclusive"] - timedelta(days=1)).isoformat(),
    }
    try:
        spec = await plan_request(payload.message, data_range, previous)
    except PlannerError as exc:
        raise HTTPException(
            status_code=503,
            detail="The local language model is unavailable or returned invalid structured output",
        ) from exc

    if spec.intent == "clarification":
        sessions[session_id] = {"updated_at": now, "last_spec": previous}
        return AnalysisResponse(
            session_id=session_id,
            status="clarification",
            answer=spec.message or "Please specify the metric, time period, or location you want to analyze.",
            report_spec=spec,
            provenance={"approved_period": data_range},
        )
    if spec.intent == "unsupported":
        sessions[session_id] = {"updated_at": now, "last_spec": previous}
        return AnalysisResponse(
            session_id=session_id,
            status="unsupported",
            answer=spec.message or "This request is outside the approved taxi analytics catalogue.",
            report_spec=spec,
            provenance={"approved_period": data_range},
        )

    try:
        rows, provenance = await run_in_threadpool(analytics.execute, spec)
    except RequestValidationError as exc:
        return AnalysisResponse(
            session_id=session_id,
            status="unsupported",
            answer=str(exc),
            report_spec=spec,
            provenance={"approved_period": data_range},
        )
    except Exception as exc:
        logger.exception(
            "Approved metric query failed for metrics=%s dimensions=%s",
            spec.metrics,
            spec.dimensions,
        )
        raise HTTPException(status_code=503, detail="The approved metric query could not be completed") from exc

    provenance["planner_model"] = settings.llm_model
    answer = await explain_results(payload.message, spec, rows, provenance)
    draft = draft_store.create(spec, rows, provenance)
    preview = _preview(draft.draft_id, spec, rows, provenance)
    sessions[session_id] = {
        "updated_at": now,
        "last_spec": spec,
        "last_question": payload.message,
    }
    return AnalysisResponse(
        session_id=session_id,
        status="complete",
        answer=answer,
        report_spec=spec,
        rows=rows,
        provenance=provenance,
        metric_definitions=_metric_definitions(spec.metrics),
        chart_preview=preview,
    )


@app.get("/api/drafts/{draft_id}")
def get_draft(draft_id: str):
    draft = draft_store.get(draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Draft not found; drafts expire when the AI service restarts")
    return {
        "draft_id": draft.draft_id,
        "title": draft.spec.title,
        "report_spec": draft.spec.model_dump(mode="json"),
        "rows": draft.rows,
        "provenance": draft.provenance,
        "superset_dashboard_id": draft.superset_dashboard_id,
        "superset_dashboard_url": draft.superset_dashboard_url,
        "published": draft.published,
    }


@app.post("/api/drafts/{draft_id}/superset")
async def stage_superset_draft(draft_id: str):
    draft = draft_store.get(draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Draft not found; run the analysis again")
    if draft.superset_dashboard_id is not None:
        return {
            "dashboard_id": draft.superset_dashboard_id,
            "dashboard_url": draft.superset_dashboard_url,
            "published": draft.published,
        }
    try:
        created = await publisher.create_unpublished_draft(draft.spec, draft.provenance)
    except SupersetApiError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    draft.superset_chart_id = created["chart_id"]
    draft.superset_dashboard_id = created["dashboard_id"]
    draft.superset_dashboard_url = created["dashboard_url"]
    return created


@app.post("/api/drafts/{draft_id}/publish")
async def publish_draft(draft_id: str, confirmation: PublishRequest):
    if not confirmation.confirmed:
        raise HTTPException(status_code=409, detail="Explicit confirmation is required to publish")
    draft = draft_store.get(draft_id)
    if draft is None or draft.superset_dashboard_id is None:
        raise HTTPException(status_code=409, detail="Stage and review this draft in Superset before publishing")
    if draft.published:
        return {"published": True, "dashboard_url": draft.superset_dashboard_url}
    try:
        url = await publisher.publish(draft.superset_dashboard_id)
    except SupersetApiError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    draft.published = True
    draft.superset_dashboard_url = url
    return {"published": True, "dashboard_url": url}
