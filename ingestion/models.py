"""Typed results returned by each stage."""
from dataclasses import dataclass
from typing import Literal, Optional


@dataclass
class ValidationResult:
    valid: bool
    size_bytes: int
    checksum_sha256: Optional[str] = None
    error: Optional[str] = None


@dataclass
class SourceCheck:
    """Result of a HEAD request against the TLC CDN (Q5: check source)."""
    available: bool
    size_bytes: Optional[int] = None
    last_modified: Optional[str] = None


@dataclass
class IngestResult:
    status: Literal["ingested", "skipped", "failed"]
    year: int
    month: int
    batch_id: Optional[str] = None
    row_count: Optional[int] = None
    schema_hash: Optional[str] = None
    drift_detected: bool = False
    error: Optional[str] = None