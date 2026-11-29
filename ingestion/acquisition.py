"""Acquisition: HEAD check → fetch → validate → land (MinIO)."""
import hashlib
from pathlib import Path
import requests
import boto3
from botocore.exceptions import ClientError
from ingestion import config
from ingestion.models import SourceCheck, ValidationResult


class SourceNotAvailable(Exception):
    """The requested file is not yet published on the TLC CDN."""


# ------------------------------------------------------------
# Q5: check source BEFORE fetch (HEAD request, no body)
# ------------------------------------------------------------
def head_source(year: int, month: int) -> SourceCheck:
    url = config.build_source_url(year, month)
    try:
        resp = requests.head(url, timeout=10, allow_redirects=True)
    except requests.RequestException:
        return SourceCheck(available=False)
    if resp.status_code != 200:
        return SourceCheck(available=False)
    return SourceCheck(
        available=True,
        size_bytes=int(resp.headers["Content-Length"]) if "Content-Length" in resp.headers else None,
        last_modified=resp.headers.get("Last-Modified"),
    )


# ------------------------------------------------------------
# Q2: fetch
# ------------------------------------------------------------
def fetch(year: int, month: int) -> Path:
    url = config.build_source_url(year, month)
    config.TMP_DIR.mkdir(parents=True, exist_ok=True)
    dest = config.TMP_DIR / config.build_source_filename(year, month)

    with requests.get(url, stream=True, timeout=config.HTTP_TIMEOUT_SEC) as resp:
        if resp.status_code == 404:
            raise SourceNotAvailable(f"Not yet published: {url}")
        resp.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
    return dest


# ------------------------------------------------------------
# Q2: validate (post-download)
# ------------------------------------------------------------
def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def validate(path: Path) -> ValidationResult:
    if not path.exists():
        return ValidationResult(valid=False, size_bytes=0, error="file_not_found")

    size = path.stat().st_size
    if size < config.MIN_FILE_SIZE:
        return ValidationResult(
            valid=False, size_bytes=size,
            error=f"file_too_small ({size} < {config.MIN_FILE_SIZE})",
        )

    # Parquet files start AND end with magic bytes "PAR1"
    with open(path, "rb") as f:
        head = f.read(4)
        f.seek(-4, 2)
        tail = f.read(4)

    if head != b"PAR1" or tail != b"PAR1":
        return ValidationResult(valid=False, size_bytes=size, error="invalid_parquet_magic")

    return ValidationResult(valid=True, size_bytes=size, checksum_sha256=_sha256(path))


# ------------------------------------------------------------
# Q2: land (upload to MinIO, partitioned)
# ------------------------------------------------------------
def _s3_client():
    return boto3.client(
        "s3",
        endpoint_url=f"http://{config.MINIO_ENDPOINT}",
        aws_access_key_id=config.MINIO_ROOT_USER,
        aws_secret_access_key=config.MINIO_ROOT_PASSWORD,
        region_name="us-east-1",
    )


def land(local_path: Path, year: int, month: int) -> str:
    client = _s3_client()
    bucket = config.MINIO_BUCKET_RAW

    try:
        client.head_bucket(Bucket=bucket)
    except ClientError as e:
        if e.response["Error"]["Code"] in ("404", "NoSuchBucket"):
            client.create_bucket(Bucket=bucket)
        else:
            raise

    key = f"yellow/year={year}/month={month:02d}/{local_path.name}"
    client.upload_file(str(local_path), bucket, key)
    return f"s3://{bucket}/{key}"