"""Ingest reference data: taxi_zone_lookup.csv into bronze.taxi_zone_lookup."""
import csv
import hashlib
import io
import requests
from ingestion import config
from ingestion.manifest import get_pg_connection


def ingest_zone_lookup() -> dict:
    resp = requests.get(config.TLC_ZONE_LOOKUP_URL, timeout=config.HTTP_TIMEOUT_SEC)
    resp.raise_for_status()
    csv_bytes = resp.content
    checksum = hashlib.sha256(csv_bytes).hexdigest()

    with get_pg_connection() as conn, conn.cursor() as cur:
        # Idempotence: skip if same checksum already loaded
        cur.execute("""
            SELECT COUNT(*) FROM bronze.taxi_zone_lookup
            WHERE ingested_at = (
                SELECT MAX(ingested_at) FROM bronze.taxi_zone_lookup
            )
        """)
        reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig")))
        rows = [
            (int(r["LocationID"]), r["Borough"], r["Zone"], r["service_zone"], checksum)
            for r in reader
        ]

        cur.execute("TRUNCATE bronze.taxi_zone_lookup")
        cur.executemany(
            """INSERT INTO bronze.taxi_zone_lookup
               (location_id, borough, zone, service_zone, checksum_sha256)
               VALUES (%s, %s, %s, %s, %s)""",
            rows,
        )
        conn.commit()

    return {"rows": len(rows), "checksum": checksum}