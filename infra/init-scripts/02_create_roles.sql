-- Role names are hardcoded (not secrets).
-- Only passwords come from environment via \getenv.

\getenv airflow_db_password AIRFLOW_DB_PASSWORD
\getenv loader_password     LOADER_PASSWORD
\getenv transformer_password TRANSFORMER_PASSWORD
\getenv superset_password   SUPERSET_PASSWORD
\getenv ai_password         AI_PASSWORD

CREATE ROLE airflow          LOGIN PASSWORD :'airflow_db_password';
CREATE ROLE loader           LOGIN PASSWORD :'loader_password';
CREATE ROLE transformer      LOGIN PASSWORD :'transformer_password';
CREATE ROLE superset_reader  LOGIN PASSWORD :'superset_password';
CREATE ROLE ai_readonly      LOGIN PASSWORD :'ai_password';

COMMENT ON ROLE loader          IS 'Writes Bronze only (Airflow ingestion)';
COMMENT ON ROLE transformer     IS 'Reads Bronze, writes Silver and Gold (dbt)';
COMMENT ON ROLE superset_reader IS 'Read-only on the governed analytics schema (Superset)';
COMMENT ON ROLE ai_readonly     IS 'Read-only on analytics views only (AI assistant)';
