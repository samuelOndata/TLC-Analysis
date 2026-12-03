-- Create or synchronize the dedicated Superset metadata role and database.
-- This script is both a Postgres init script for fresh volumes and mounted into
-- the superset-db-init Compose service for already-initialized volumes.

\getenv superset_db_name SUPERSET_DB_NAME
\getenv superset_db_user SUPERSET_DB_USER
\getenv superset_db_password SUPERSET_DB_PASSWORD

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'superset_db_user', :'superset_db_password')
WHERE NOT EXISTS (
    SELECT 1 FROM pg_roles WHERE rolname = :'superset_db_user'
)
\gexec

SELECT format('ALTER ROLE %I WITH LOGIN PASSWORD %L', :'superset_db_user', :'superset_db_password')
\gexec

SELECT format('CREATE DATABASE %I OWNER %I', :'superset_db_name', :'superset_db_user')
WHERE NOT EXISTS (
    SELECT 1 FROM pg_database WHERE datname = :'superset_db_name'
)
\gexec

SELECT format('ALTER DATABASE %I OWNER TO %I', :'superset_db_name', :'superset_db_user')
\gexec

\connect :"superset_db_name"
GRANT ALL ON SCHEMA public TO :"superset_db_user";
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO :"superset_db_user";
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO :"superset_db_user";
