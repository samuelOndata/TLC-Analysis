"""ingest_month: HEAD check → fetch → validate → land → load bronze, with CLI."""
import argparse
import sys
from dataclasses import asdict
from ingestion import config, acquisition, manifest, bronze
from ingestion.models import IngestResult


def ingest_month(year: int, month: int) -> IngestResult:
    source_url  = config.build_source_url(year, month)
    source_file = config.build_source_filename(year, month)

    # Q5: check source BEFORE fetching
    check = acquisition.head_source(year, month)
    if not check.available:
        return IngestResult(status="skipped", year=year, month=month,
                            error="source_not_available")

    # Q2: fetch
    try:
        local_path = acquisition.fetch(year, month)
    except acquisition.SourceNotAvailable as e:
        return IngestResult(status="skipped", year=year, month=month,
                            error=f"source_not_available: {e}")
    except Exception as e:
        return IngestResult(status="failed", year=year, month=month,
                            error=f"fetch_error: {e}")

    # Q2: validate (post-download)
    val = acquisition.validate(local_path)
    if not val.valid:
        local_path.unlink(missing_ok=True)
        return IngestResult(status="failed", year=year, month=month,
                            error=f"validation_error: {val.error}")

    with manifest.get_pg_connection() as conn, conn.cursor() as cur:
        # Idempotence + resume: handles 'loaded', 'failed', 'landed', 'validated'
        batch_id, action = manifest.create_or_resume_entry(
            cur, year, month, source_url, source_file,
            val.checksum_sha256, val.size_bytes,
        )
        conn.commit()

        if action == "already_loaded":
            local_path.unlink(missing_ok=True)
            return IngestResult(status="skipped", year=year, month=month,
                                batch_id=batch_id, error="already_ingested")

        # Q5: land to MinIO first
        try:
            s3_path = acquisition.land(local_path, year, month)
            manifest.update_status(cur, batch_id, "landed")
            conn.commit()
        except Exception as e:
            conn.rollback()
            manifest.update_status(cur, batch_id, "failed",
                                   error_message=f"landing_error: {e}")
            conn.commit()
            local_path.unlink(missing_ok=True)
            return IngestResult(status="failed", year=year, month=month,
                                batch_id=batch_id, error=f"landing_error: {e}")

        # Data is now in MinIO → delete local (Bronze will read from MinIO)
        local_path.unlink(missing_ok=True)

        # Q5: load bronze FROM MinIO
        try:
            row_count, schema_hash, drift, schema_cols = bronze.load_to_bronze(
                cur, s3_path, batch_id, year, month, source_file,
            )
        except Exception as e:
            conn.rollback()  # ✅ FIX: Reset the transaction
            manifest.update_status(cur, batch_id, "failed",
                                   error_message=f"bronze_error: {e}")
            conn.commit()
            return IngestResult(status="failed", year=year, month=month,
                                batch_id=batch_id, error=f"bronze_error: {e}")

        # Finalize
        manifest.update_status(cur, batch_id, "loaded",
                               row_count=row_count, 
                               schema_hash=schema_hash,
                               schema_columns=schema_cols)
        cur.execute(
            "UPDATE bronze.ingestion_manifest SET ingested_at = now() WHERE batch_id = %s",
            (batch_id,),
        )
        manifest.mark_superseded(cur, year, month, keep_batch_id=batch_id)
        conn.commit()

    return IngestResult(status="ingested", year=year, month=month,
                        batch_id=batch_id, row_count=row_count,
                        schema_hash=schema_hash, drift_detected=drift)


def main():
    p = argparse.ArgumentParser(description="Ingest one month of TLC Yellow Taxi data.")
    p.add_argument("--year",  type=int, required=True)
    p.add_argument("--month", type=int, required=True)
    args = p.parse_args()

    result = ingest_month(args.year, args.month)
    print(asdict(result))
    sys.exit(0 if result.status != "failed" else 1)


if __name__ == "__main__":
    main()