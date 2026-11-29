"""Manifest lifecycle + PostgreSQL connection helper (least-privilege loader)."""
from contextlib import contextmanager
from typing import Optional, Tuple
import psycopg2
from ingestion import config


@contextmanager
def get_pg_connection():
    conn = psycopg2.connect(
        host=config.POSTGRES_HOST,
        port=config.POSTGRES_PORT,
        dbname=config.POSTGRES_DB,
        user="loader",
        password=config.LOADER_PASSWORD,
    )
    try:
        yield conn
    finally:
        conn.close()


def get_existing_entry(cur, year: int, month: int, checksum: str) -> Optional[Tuple[str, str]]:
    """Returns (batch_id, status) for any existing entry with this (year, month, checksum)."""
    cur.execute(
        """SELECT batch_id, status FROM bronze.ingestion_manifest
           WHERE year=%s AND month=%s AND checksum_sha256=%s""",
        (year, month, checksum),
    )
    row = cur.fetchone()
    return (str(row[0]), row[1]) if row else None


def create_or_resume_entry(cur, year, month, source_url, source_file,
                           checksum, size_bytes) -> Tuple[str, str]:
    """
    Returns (batch_id, action) where action is:
      - 'already_loaded'  → skip
      - 'resumed'         → reuse existing batch_id, retry
      - 'created'         → new batch
    """
    existing = get_existing_entry(cur, year, month, checksum)

    if existing:
        batch_id, status = existing
        if status == "loaded":
            return (batch_id, "already_loaded")
        cur.execute(
            """UPDATE bronze.ingestion_manifest
               SET status='validated', error_message=NULL, updated_at=now()
               WHERE batch_id=%s""",
            (batch_id,),
        )
        return (batch_id, "resumed")

    cur.execute(
        """INSERT INTO bronze.ingestion_manifest
           (year, month, source_url, source_file, checksum_sha256, size_bytes, status)
           VALUES (%s, %s, %s, %s, %s, %s, 'validated')
           RETURNING batch_id""",
        (year, month, source_url, source_file, checksum, size_bytes),
    )
    return (str(cur.fetchone()[0]), "created")


def update_status(cur, batch_id: str, status: str, **fields) -> None:
    allowed = {"row_count", "schema_hash", "schema_columns",
               "error_message", "dag_run_id"}
    extras = {k: v for k, v in fields.items() if k in allowed}
    set_clause = "status = %s, updated_at = now()"
    params = [status]
    for k, v in extras.items():
        set_clause += f", {k} = %s"
        params.append(v)
    params.append(batch_id)
    cur.execute(
        f"UPDATE bronze.ingestion_manifest SET {set_clause} WHERE batch_id = %s",
        params,
    )


def mark_superseded(cur, year: int, month: int, keep_batch_id: str) -> None:
    cur.execute(
        """UPDATE bronze.ingestion_manifest
           SET status='skipped', error_message='superseded by ' || %s::text
           WHERE year=%s AND month=%s AND batch_id<>%s AND status='loaded'""",
        (keep_batch_id, year, month, keep_batch_id),
    )