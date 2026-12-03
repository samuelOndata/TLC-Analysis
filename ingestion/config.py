"""Centralized configuration loaded from environment variables."""
import os
from pathlib import Path
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env", override=False)

# PostgreSQL
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_DB   = os.getenv("POSTGRES_DB", "warehouse")
LOADER_PASSWORD = os.getenv("LOADER_PASSWORD", "")

# MinIO
MINIO_ENDPOINT      = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ROOT_USER     = os.getenv("MINIO_ROOT_USER", "")
MINIO_ROOT_PASSWORD = os.getenv("MINIO_ROOT_PASSWORD", "")
MINIO_BUCKET_RAW    = os.getenv("MINIO_BUCKET_RAW", "raw")
MINIO_BUCKET_REFERENCE    = os.getenv("MINIO_BUCKET_REFERENCE", "reference")

# TLC
TLC_BASE_URL        = os.getenv("TLC_BASE_URL", "https://d37ci6vzurychx.cloudfront.net/trip-data")
TLC_ZONE_LOOKUP_URL = os.getenv("TLC_ZONE_LOOKUP_URL", "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv")

# Tuning
TMP_DIR          = Path(os.getenv("INGESTION_TMP_DIR", "/tmp/nyc_taxi"))
MIN_FILE_SIZE    = int(os.getenv("MIN_FILE_SIZE", "1000000"))
HTTP_TIMEOUT_SEC = int(os.getenv("HTTP_TIMEOUT_SEC", "120"))

# Landing mode: "minio" (production) or "local" (testing)
LANDING_MODE      = os.getenv("LANDING_MODE", "minio")
LANDING_LOCAL_DIR = Path(os.getenv("LANDING_LOCAL_DIR", "data/raw"))

def build_source_url(year: int, month: int) -> str:
    return f"{TLC_BASE_URL}/yellow_tripdata_{year}-{month:02d}.parquet"


def build_source_filename(year: int, month: int) -> str:
    return f"yellow_tripdata_{year}-{month:02d}.parquet"