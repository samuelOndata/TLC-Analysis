"""Superset configuration for the local Docker Compose stack."""
import os
from urllib.parse import quote_plus


SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

_db_user = quote_plus(os.environ["SUPERSET_DB_USER"])
_db_password = quote_plus(os.environ["SUPERSET_DB_PASSWORD"])
_db_name = quote_plus(os.environ["SUPERSET_DB_NAME"])
_db_host = os.environ.get("SUPERSET_DB_HOST", "postgres")
_db_port = os.environ.get("SUPERSET_DB_PORT", "5432")

# Superset's own metadata store is separate from the taxi warehouse database.
SQLALCHEMY_DATABASE_URI = (
    f"postgresql+psycopg2://{_db_user}:{_db_password}"
    f"@{_db_host}:{_db_port}/{_db_name}"
)

# Local development only; Compose publishes the web UI on localhost.
TALISMAN_ENABLED = False
ROW_LIMIT = 5000
