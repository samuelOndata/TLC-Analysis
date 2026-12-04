from dataclasses import dataclass
from pathlib import Path
import re

import yaml

from app.config import settings


SOURCE_TABLE = "analytics.certified_trips"
IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*$")


@dataclass(frozen=True)
class Metric:
    name: str
    label: str
    description: str
    expression: str
    dimensions: tuple[str, ...]
    caveats: tuple[str, ...]


@dataclass(frozen=True)
class Dimension:
    name: str
    column: str


def load_catalogue() -> tuple[dict[str, Metric], dict[str, Dimension]]:
    path = Path(settings.metric_catalogue_path)
    if not path.exists():
        path = Path(__file__).resolve().parent.parent / "engineering/dbt/metric_catalogue.yml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if raw.get("source_model") != SOURCE_TABLE:
        raise ValueError(f"AI queries are restricted to {SOURCE_TABLE}")

    metrics: dict[str, Metric] = {}
    for item in raw.get("metrics", []):
        name = item["name"]
        expression = item["expression"]
        if not IDENTIFIER.fullmatch(name) or not expression.strip():
            raise ValueError(f"Invalid trusted metric definition: {name}")
        metrics[name] = Metric(
            name=name,
            label=item.get("label", name.replace("_", " ").title()),
            description=item.get("description", ""),
            expression=expression,
            dimensions=tuple(item.get("dimensions", [])),
            caveats=tuple(item.get("caveats", [])),
        )

    dimensions: dict[str, Dimension] = {}
    for name, item in raw.get("semantic_dimensions", {}).items():
        column = item["expression"].rsplit(".", 1)[-1]
        if not IDENTIFIER.fullmatch(name) or not IDENTIFIER.fullmatch(column):
            raise ValueError(f"Invalid trusted dimension definition: {name}")
        dimensions[name] = Dimension(name=name, column=column)
    if not metrics or not dimensions:
        raise ValueError("The metric catalogue must define metrics and dimensions")
    return metrics, dimensions


METRICS, DIMENSIONS = load_catalogue()
