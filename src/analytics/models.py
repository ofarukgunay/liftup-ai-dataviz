"""Shared analysis contracts. Column references are stable IDs from the profiler."""

from dataclasses import dataclass, field
from typing import Any, Literal

import pandas as pd

from src.data.filters import FilterDefinition
from src.data.profiler import TableProfile


class PlanError(ValueError):
    """A plan or its computed values cannot be displayed safely."""


Filters = dict[str, dict[str, Any]]


@dataclass(frozen=True)
class AnalysisPlan:
    chart_type: Literal["pie", "bar", "line", "scatter"]
    group_by: str  # Category, ordered axis, or scatter X.
    measure: str | None = None
    aggregation: Literal["sum", "mean", "count", "min", "max"] | None = None
    filters: Filters = field(default_factory=dict)
    color: str | None = None  # Series or category, independent of the palette.
    table_id: str | None = None
    data_version: str | None = None


@dataclass(frozen=True)
class FilterResult:
    data: pd.DataFrame
    controls: tuple[FilterDefinition, ...]
    unmatched: dict[str, tuple]


@dataclass(frozen=True)
class ComputedResult:
    plan: AnalysisPlan
    data: pd.DataFrame  # x, y, optional color and pie share (0..1)
    row_count: int  # Source rows after filtering, before grouping.
    labels: dict[str, str]
    controls: tuple[FilterDefinition, ...]
    unmatched: dict[str, tuple]
    warnings: tuple[str, ...] = ()


def llm_columns(table: TableProfile) -> list[dict]:
    """Build the parser's metadata-only profile. Never include sample values."""
    kinds = {"measure": "number", "category": "category", "date": "date", "boolean": "boolean"}
    return [
        {"name": c.column_id, "type": kinds.get(c.role.value, "text"),
         "role": c.role.value, "unit": c.unit}
        for c in table.columns if not c.is_empty and not c.is_ambiguous
    ]
