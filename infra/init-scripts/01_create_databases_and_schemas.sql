-- Airflow metadata database.
CREATE DATABASE airflow;

-- Superset metadata database and login are created by
-- 05_create_superset_metadata.sql. That script also runs as a Compose
-- bootstrap service so it works with an existing Postgres data volume.

-- Medallion schemas in warehouse (the default DB).
CREATE SCHEMA bronze;
CREATE SCHEMA silver;
CREATE SCHEMA gold;
CREATE SCHEMA analytics;

COMMENT ON SCHEMA bronze    IS 'Raw source-aligned data + ingestion metadata';
COMMENT ON SCHEMA silver    IS 'Cleaned, typed, quality-flagged data';
COMMENT ON SCHEMA gold      IS 'Star schema: facts and dimensions';
COMMENT ON SCHEMA analytics IS 'Approved datasets and data-quality views for BI and AI';
