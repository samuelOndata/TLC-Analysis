
"""Ingestion package public API.

Keep the pipeline import lazy so lightweight helpers (for example orchestration
policies) can be imported and tested without loading cloud/database clients.
"""


def __getattr__(name: str):
    if name == "ingest_month":
        from ingestion.pipeline import ingest_month

        return ingest_month
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = ["ingest_month"]
