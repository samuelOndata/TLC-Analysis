from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from app.schemas import ReportSpec


@dataclass
class Draft:
    draft_id: str
    spec: ReportSpec
    rows: list[dict]
    provenance: dict
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    superset_chart_id: int | None = None
    superset_dashboard_id: int | None = None
    superset_dashboard_url: str | None = None
    published: bool = False


class DraftStore:
    """Small local-development store; drafts expire when the app container restarts."""

    def __init__(self) -> None:
        self._drafts: dict[str, Draft] = {}

    def create(self, spec: ReportSpec, rows: list[dict], provenance: dict) -> Draft:
        draft = Draft(str(uuid4()), spec, rows, provenance)
        self._drafts[draft.draft_id] = draft
        return draft

    def get(self, draft_id: str) -> Draft | None:
        return self._drafts.get(draft_id)
