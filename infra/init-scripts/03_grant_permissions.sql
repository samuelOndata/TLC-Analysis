-- ============================================================
-- Airflow DB
-- ============================================================
GRANT ALL PRIVILEGES ON DATABASE airflow TO airflow;

\c airflow
GRANT ALL ON SCHEMA public TO airflow;

\c warehouse

-- ============================================================
-- loader: Bronze only
-- ============================================================
GRANT USAGE, CREATE ON SCHEMA bronze TO loader;
GRANT INSERT, UPDATE, DELETE, SELECT ON ALL TABLES IN SCHEMA bronze TO loader;
ALTER DEFAULT PRIVILEGES IN SCHEMA bronze
    GRANT INSERT, UPDATE, DELETE, SELECT ON TABLES TO loader;

-- ============================================================
-- transformer: reads Bronze, writes Silver + Gold + Analytics
-- ============================================================
GRANT USAGE ON SCHEMA bronze TO transformer;
GRANT SELECT ON ALL TABLES IN SCHEMA bronze TO transformer;

-- tables created later by postgres (04_create_tables.sql: manifest, zone lookup)
ALTER DEFAULT PRIVILEGES IN SCHEMA bronze
    GRANT SELECT ON TABLES TO transformer;

-- yellow_trips is created later by `loader` (bronze.py), so cover its future tables too
ALTER DEFAULT PRIVILEGES FOR ROLE loader IN SCHEMA bronze
    GRANT SELECT ON TABLES TO transformer;

GRANT USAGE, CREATE ON SCHEMA silver    TO transformer;
GRANT USAGE, CREATE ON SCHEMA gold      TO transformer;
GRANT USAGE, CREATE ON SCHEMA analytics TO transformer;

GRANT ALL ON ALL TABLES IN SCHEMA silver    TO transformer;
GRANT ALL ON ALL TABLES IN SCHEMA gold      TO transformer;
GRANT ALL ON ALL TABLES IN SCHEMA analytics TO transformer;

ALTER DEFAULT PRIVILEGES IN SCHEMA silver    GRANT ALL ON TABLES TO transformer;
ALTER DEFAULT PRIVILEGES IN SCHEMA gold      GRANT ALL ON TABLES TO transformer;
ALTER DEFAULT PRIVILEGES IN SCHEMA analytics GRANT ALL ON TABLES TO transformer;

-- ============================================================
-- superset_reader: SELECT on the governed analytics interface only
-- ============================================================
-- Includes certified_trips, dq_monthly_summary, and all six dashboard aggregates.
-- Existing analytics objects and future dbt-created analytics tables are covered.
-- Revoke any earlier broad access so rerunning these grants cannot leave
-- Superset able to bypass analytics approval rules through Gold.
REVOKE ALL ON SCHEMA gold FROM superset_reader;
REVOKE SELECT ON ALL TABLES IN SCHEMA gold FROM superset_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE transformer IN SCHEMA gold
    REVOKE SELECT ON TABLES FROM superset_reader;

GRANT USAGE ON SCHEMA analytics TO superset_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO superset_reader;

ALTER DEFAULT PRIVILEGES FOR ROLE transformer IN SCHEMA analytics
    GRANT SELECT ON TABLES TO superset_reader;

-- ============================================================
-- ai_readonly: analytics views ONLY (no gold, no silver, no bronze)
-- ============================================================
REVOKE ALL ON SCHEMA bronze, silver, gold FROM ai_readonly;
REVOKE SELECT ON ALL TABLES IN SCHEMA bronze, silver, gold FROM ai_readonly;

GRANT USAGE ON SCHEMA analytics TO ai_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO ai_readonly;

ALTER DEFAULT PRIVILEGES FOR ROLE transformer IN SCHEMA analytics
    GRANT SELECT ON TABLES TO ai_readonly;
