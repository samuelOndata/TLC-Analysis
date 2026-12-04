from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    database_host: str = os.getenv("AI_DATABASE_HOST", "postgres")
    database_port: int = int(os.getenv("AI_DATABASE_PORT", "5432"))
    database_name: str = os.getenv("AI_DATABASE_NAME", "warehouse")
    database_user: str = os.getenv("AI_DATABASE_USER", "ai_readonly")
    database_password: str = os.getenv("AI_DATABASE_PASSWORD", "")
    statement_timeout_ms: int = int(os.getenv("AI_STATEMENT_TIMEOUT_MS", "8000"))
    query_row_limit: int = int(os.getenv("AI_QUERY_ROW_LIMIT", "100"))
    llm_base_url: str = os.getenv(
        "AI_LLM_BASE_URL", "http://host.docker.internal:11434"
    ).rstrip("/")
    llm_model: str = os.getenv("AI_MODEL", "qwen3:1.7b")
    llm_timeout_seconds: float = float(os.getenv("AI_LLM_TIMEOUT_SECONDS", "60"))
    metric_catalogue_path: str = os.getenv(
        "AI_METRIC_CATALOGUE_PATH", "/app/metric_catalogue.yml"
    )
    superset_url: str = os.getenv("AI_SUPERSET_URL", "http://superset:8088").rstrip("/")
    superset_public_url: str = os.getenv(
        "AI_SUPERSET_PUBLIC_URL", "http://localhost:8088"
    ).rstrip("/")
    superset_username: str = os.getenv("AI_SUPERSET_USERNAME", "")
    superset_password: str = os.getenv("AI_SUPERSET_PASSWORD", "")
    superset_dataset_id: int = int(os.getenv("AI_SUPERSET_DATASET_ID", "0"))


settings = Settings()
