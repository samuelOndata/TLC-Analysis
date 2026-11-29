-- Bronze tables: manifest (Q2/Q5) + zone lookup (Q2 reference data).
-- Runs after 03 so that `loader` inherits INSERT/UPDATE/DELETE/SELECT via
-- the ALTER DEFAULT PRIVILEGES set in 03_grant_permissions.sql.

-- ============================================================
-- Ingestion manifest: source of truth for idempotence and drift
-- ============================================================
CREATE TABLE bronze.ingestion_manifest (
    batch_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    year             INT  NOT NULL,
    month            INT  NOT NULL CHECK (month BETWEEN 1 AND 12),
    source_url       TEXT NOT NULL,
    source_file      TEXT NOT NULL,
    checksum_sha256  TEXT NOT NULL,
    size_bytes       BIGINT NOT NULL,
    row_count        BIGINT,
    schema_hash      TEXT,
    schema_columns   JSONB,
    status           TEXT NOT NULL DEFAULT 'pending'
                     CHECK (status IN
                       ('pending','fetched','validated','landed','loaded','skipped','failed')),
    error_message    TEXT,
    dag_run_id       TEXT,
    ingested_at      TIMESTAMPTZ,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (year, month, checksum_sha256)
);

CREATE INDEX idx_manifest_ym     ON bronze.ingestion_manifest (year, month);
CREATE INDEX idx_manifest_status ON bronze.ingestion_manifest (status);

COMMENT ON TABLE  bronze.ingestion_manifest IS
    'One row per (month, checksum) ingestion. Source of truth for idempotence and drift detection.';
COMMENT ON COLUMN bronze.ingestion_manifest.schema_hash IS
    'SHA-256 of sorted (column_name, data_type) pairs — changes signal schema drift';

-- ============================================================
-- TLC zone lookup: 265 rows, populated by DAG 1 (nyc_taxi_reference_data)
-- ============================================================
CREATE TABLE bronze.taxi_zone_lookup (
    location_id  INTEGER PRIMARY KEY,
    borough      TEXT NOT NULL,
    zone         TEXT NOT NULL,
    service_zone TEXT,
    checksum_sha256  TEXT,
    ingested_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE bronze.taxi_zone_lookup IS
    'TLC zone lookup. Loaded once by DAG 1 (nyc_taxi_reference_data).';
