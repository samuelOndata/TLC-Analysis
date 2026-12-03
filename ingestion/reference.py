"""Ingest reference data: taxi_zone_lookup.csv into MinIO (raw) and bronze.taxi_zone_lookup."""

import csv
import hashlib
import io

import boto3
import requests
from botocore.exceptions import ClientError

from ingestion import config
from ingestion.manifest import get_pg_connection

MIN_EXPECTED_ZONES = 200   # TLC publishes 265; refuse to replace the table with less


def _s3_client():
    return boto3.client(
        "s3",
        endpoint_url=f"http://{config.MINIO_ENDPOINT}",
        aws_access_key_id=config.MINIO_ROOT_USER,
        aws_secret_access_key=config.MINIO_ROOT_PASSWORD,
        region_name="us-east-1",
    )


def _land_raw_csv(csv_bytes: bytes, checksum: str) -> str:
    """Store the raw CSV in MinIO under a checksum-based key (idempotent)."""
    s3 = _s3_client()
    bucket = config.MINIO_BUCKET_REFERENCE
    try:
        s3.head_bucket(Bucket=bucket)
    except ClientError:
        s3.create_bucket(Bucket=bucket)
    key = f"taxi_zone_lookup/checksum={checksum[:12]}/taxi_zone_lookup.csv"
    s3.put_object(Bucket=bucket, Key=key, Body=csv_bytes)
    return f"s3://{bucket}/{key}"


def ingest_zone_lookup() -> dict:
    resp = requests.get(config.TLC_ZONE_LOOKUP_URL, timeout=config.HTTP_TIMEOUT_SEC)
    resp.raise_for_status()
    csv_bytes = resp.content
    checksum = hashlib.sha256(csv_bytes).hexdigest()

    # Parse and validate BEFORE touching storage or the database
    reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig")))
    rows = [
        (int(r["LocationID"]), r["Borough"], r["Zone"], r["service_zone"], checksum)
        for r in reader
    ]
    if len(rows) < MIN_EXPECTED_ZONES:
        raise ValueError(
            f"Zone lookup looks truncated: {len(rows)} rows (expected >= {MIN_EXPECTED_ZONES})"
        )

    # Land the raw file (validated, checksummed) in object storage
    s3_path = _land_raw_csv(csv_bytes, checksum)

    with get_pg_connection() as conn, conn.cursor() as cur:
        conn.autocommit = False        # DELETE + INSERT must be one transaction

        # Idempotence: skip if exactly this file is already loaded
        cur.execute(
            "SELECT checksum_sha256, COUNT(*) FROM bronze.taxi_zone_lookup "
            "GROUP BY checksum_sha256"
        )
        loaded = cur.fetchall()
        if len(loaded) == 1 and loaded[0][0] == checksum:
            print(f"Zone lookup unchanged (checksum {checksum[:12]}): skipped")
            return {"rows": loaded[0][1], "checksum": checksum,
                    "status": "skipped", "s3_path": s3_path}

        # Atomic replace: readers (dbt) see the old rows until the commit
        cur.execute("DELETE FROM bronze.taxi_zone_lookup")
        cur.executemany(
            """INSERT INTO bronze.taxi_zone_lookup
               (location_id, borough, zone, service_zone, checksum_sha256)
               VALUES (%s, %s, %s, %s, %s)""",
            rows,
        )
        conn.commit()

    print(f"Zone lookup loaded: {len(rows)} rows, checksum {checksum[:12]}, raw at {s3_path}")
    return {"rows": len(rows), "checksum": checksum,
            "status": "loaded", "s3_path": s3_path}