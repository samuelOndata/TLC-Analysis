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
GRANT USAGE, CREATE ON SCHEMA bronze TO loader;                    -- ✅ CREATE sur le schéma
GRANT INSERT, UPDATE, DELETE, SELECT ON ALL TABLES IN SCHEMA bronze TO loader;   -- ✅ pas CREATE ici
ALTER DEFAULT PRIVILEGES IN SCHEMA bronze
    GRANT INSERT, UPDATE, DELETE, SELECT ON TABLES TO loader;

-- ============================================================
-- transformer: reads Bronze, writes Silver + Gold
-- ============================================================
GRANT USAGE ON SCHEMA bronze TO transformer;
GRANT SELECT ON ALL TABLES IN SCHEMA bronze TO transformer;

GRANT USAGE, CREATE ON SCHEMA silver TO transformer;
GRANT USAGE, CREATE ON SCHEMA gold   TO transformer;
GRANT ALL ON ALL TABLES IN SCHEMA silver TO transformer;
GRANT ALL ON ALL TABLES IN SCHEMA gold   TO transformer;

ALTER DEFAULT PRIVILEGES IN SCHEMA silver GRANT ALL ON TABLES TO transformer;
ALTER DEFAULT PRIVILEGES IN SCHEMA gold   GRANT ALL ON TABLES TO transformer;

-- ============================================================
-- superset_reader: SELECT on gold + analytics
-- ============================================================
GRANT USAGE ON SCHEMA gold      TO superset_reader;
GRANT USAGE ON SCHEMA analytics TO superset_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA gold      TO superset_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO superset_reader;

ALTER DEFAULT PRIVILEGES FOR ROLE transformer IN SCHEMA gold
    GRANT SELECT ON TABLES TO superset_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE transformer IN SCHEMA analytics
    GRANT SELECT ON TABLES TO superset_reader;

-- ============================================================
-- ai_readonly: analytics views ONLY (no gold, no silver, no bronze)
-- ============================================================
GRANT USAGE ON SCHEMA analytics TO ai_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO ai_readonly;

ALTER DEFAULT PRIVILEGES FOR ROLE transformer IN SCHEMA analytics
    GRANT SELECT ON TABLES TO ai_readonly;