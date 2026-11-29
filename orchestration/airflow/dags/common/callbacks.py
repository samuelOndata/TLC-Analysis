"""Shared Airflow callbacks."""
import logging
from airflow.models import TaskInstance

logger = logging.getLogger(__name__)


def on_failure(context: dict) -> None:
    ti: TaskInstance = context["task_instance"]
    logger.error(
        "TASK FAILED | dag=%s task=%s run=%s try=%d error=%s",
        ti.dag_id, ti.task_id, ti.run_id, ti.try_number,
        context.get("exception"),
    )