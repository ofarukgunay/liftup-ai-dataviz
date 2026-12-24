"""Execute a plan once, before sending any data to the renderer."""

import pandas as pd

from src.data.profiler import TableProfile
from .filters import filter_rows
from .models import AnalysisPlan, ComputedResult, PlanError
from .validator import validate_plan, validate_values


_OPERATIONS = {"sum": "Toplam", "mean": "Ortalama", "min": "En düşük", "max": "En yüksek"}


def _summarize(frame: pd.DataFrame, keys: list[str], op: str) -> pd.DataFrame:
    groups = frame.groupby(keys, sort=False, dropna=False, observed=True)
    if op == "count":
        values = groups.size()  # Count rows, even when an optional measure is null.
    elif op == "sum":
        values = groups["y"].sum(min_count=1)
    else:
        values = groups["y"].agg(op)
    return values.rename("y").reset_index()


def compute(table: TableProfile, plan: AnalysisPlan | dict) -> ComputedResult:
    """Return a chart-ready table and UI state for a manual or approved LLM plan."""
    plan = validate_plan(table, plan)
    filtered = filter_rows(table, plan.filters)
    source = filtered.data
    names = {c.column_id: c.name for c in table.columns}
    labels = {"x": names[plan.group_by], "y": "Kayıt sayısı"}
    keys = ["x"]
    frame = pd.DataFrame({"x": source[plan.group_by]})
    if plan.color is not None:
        keys.append("color")
        labels["color"] = names[plan.color]
        frame["color"] = source[plan.color]
    op = plan.aggregation
    if op != "count":
        frame["y"] = source[plan.measure]
        measure = names[plan.measure]
        labels["y"] = f"{_OPERATIONS[op]} {measure}" if op else measure

    warnings = [f"Eşleşmeyen seçim: {names[key]}" for key in filtered.unmatched]
    if source.empty:
        warnings.append("Filtrelerle eşleşen kayıt yok.")

    # Incomplete observations cannot be plotted as points on a continuous axis.
    if plan.chart_type in ("line", "scatter"):
        required = ["x", "y"] if plan.chart_type == "scatter" else ["x"]
        frame = frame.dropna(subset=required)
        if len(frame) != len(source):
            warnings.append(f"Eksik eksen değeri olan {len(source) - len(frame)} kayıt çizilemedi.")

    if op is not None:
        frame = _summarize(frame, keys, op)
    if plan.chart_type == "line":
        if frame.duplicated(keys).any():
            raise PlanError("Aynı zaman ve seri için birden çok kayıt var. Bir işlem seçin.")
        frame = frame.sort_values("x", kind="stable")

    frame = frame.reset_index(drop=True)
    validate_values(plan, frame)
    if plan.chart_type == "pie":
        total = sum(frame["y"])
        frame["share"] = [float(value / total) for value in frame["y"]]
    return ComputedResult(
        plan=plan, data=frame, row_count=len(source), labels=labels,
        controls=filtered.controls, unmatched=filtered.unmatched, warnings=tuple(warnings),
    )
