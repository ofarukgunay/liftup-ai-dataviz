"""Filter the full typed table, keeping each control independent of itself."""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from math import isfinite

import pandas as pd

from src.data.filters import generate_filters
from src.data.profiler import ColumnRole, TableProfile
from .models import FilterResult, Filters, PlanError


def _bound(value, is_date):
    if value is None:
        return None
    if is_date:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            try:
                return date.fromisoformat(value)
            except ValueError:
                pass
        raise PlanError("Tarih sınırı YYYY-MM-DD biçiminde olmalıdır.")
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)) or not isfinite(value):
        raise PlanError("Aralık sınırı sonlu bir sayı olmalıdır.")
    return Decimal(str(value))


def _bounds(spec):
    is_date = spec["kind"] == "date"
    keys = ("start", "end") if is_date else ("min", "max")
    low, high = (_bound(spec.get(k), is_date) for k in keys)
    if low is None and high is None:
        raise PlanError("En az bir aralık sınırı gerekli.")
    if low is not None and high is not None and low > high:
        raise PlanError("Aralık başlangıcı bitişten büyük olamaz.")
    return low, high


def validate_filters(table: TableProfile, filters: Filters) -> None:
    if not isinstance(filters, dict):
        raise PlanError("Filtreler sütun kimliğine göre tanımlanmalıdır.")
    columns = {c.column_id: c for c in table.columns}
    fields = {
        "date": {"start", "end"}, "number": {"min", "max"},
        "category": {"values"}, "boolean": {"value"},
        "search": {"value"}, "missing": {"value"},
    }
    for key, spec in filters.items():
        if key not in columns or key not in table.data:
            raise PlanError(f"Filtre sütunu bulunamadı: {key}")
        if not isinstance(spec, dict) or not isinstance(spec.get("kind"), str):
            raise PlanError(f"Filtre biçimi geçersiz: {key}")
        kind = spec["kind"]
        if kind not in fields or set(spec) - fields[kind] - {"kind"}:
            raise PlanError(f"Desteklenmeyen filtre veya alan: {key}")
        role = columns[key].role
        value = spec.get("value")
        if kind in ("date", "number"):
            _bounds(spec)
            valid = role == (ColumnRole.DATE if kind == "date" else ColumnRole.MEASURE)
        elif kind == "boolean":
            valid = role == ColumnRole.BOOLEAN and isinstance(value, bool)
        elif kind == "missing":
            valid = value in ("only_missing", "exclude_missing")
        else:
            valid = role in (ColumnRole.CATEGORY, ColumnRole.IDENTIFIER, ColumnRole.FREE_TEXT)
            if kind == "category":
                items = spec.get("values")
                valid = (valid and isinstance(items, (list, tuple)) and len(items) > 0
                         and all(isinstance(v, str) for v in items))
            else:
                valid = valid and isinstance(value, str) and bool(value.strip())
        if not valid:
            raise PlanError(f"Filtre sütun türüyle uyumsuz veya değeri geçersiz: {key}")


def _mask(series, spec):
    kind = spec["kind"]
    if kind == "category":
        return series.isin(spec["values"])
    if kind == "boolean":
        return series.eq(spec["value"])
    if kind == "missing":
        return series.isna() if spec["value"] == "only_missing" else series.notna()
    if kind == "search":
        return series.astype("string").str.contains(spec["value"], case=False, regex=False, na=False)

    low, high = _bounds(spec)
    # Compare calendar days, including all timestamps on the final day.
    values = pd.to_datetime(series).dt.date if kind == "date" else series
    mask = values.notna()
    if low is not None:
        mask &= values.ge(low)
    if high is not None:
        mask &= values.le(high)
    return mask


def cross_filter(table: TableProfile, filters: Filters) -> FilterResult:
    """Preview filters without requiring a complete chart plan."""
    validate_filters(table, filters)
    return filter_rows(table, filters)


def filter_rows(table: TableProfile, filters: Filters) -> FilterResult:
    """Apply validated filters. A row is visible to a control if only that control rejects it."""
    data = table.data
    rejected = {key: ~_mask(data[key], spec).fillna(False).astype(bool)
                for key, spec in filters.items()}
    failures = sum(rejected.values(), start=pd.Series(0, index=data.index, dtype="int64"))
    matched = data.loc[failures == 0]
    unmatched = {}
    for key, spec in filters.items():
        if spec["kind"] == "category":
            present = set(matched[key].dropna())
            missing = tuple(v for v in spec["values"] if v not in present)
            if missing:
                unmatched[key] = missing
        elif matched.empty:
            unmatched[key] = (spec,)

    controls = []
    kinds = {"multi_select": "category", "range": "number"}
    for control in generate_filters(table):
        key = control.column_id
        visible = failures == rejected.get(key, 0)
        values = data.loc[visible, key]
        options = control.options
        low = high = None
        if control.kind in ("date", "range"):
            non_null = values.dropna()
            if not non_null.empty:
                low, high = non_null.min(), non_null.max()
        elif control.kind == "missing":
            options = tuple(option for option, available in (
                ("only_missing", values.isna().any()), ("exclude_missing", values.notna().any())
            ) if available)
        elif control.kind in ("multi_select", "boolean"):
            options = tuple(values.dropna().unique())
        spec = filters.get(key)
        active = bool(spec and spec["kind"] == kinds.get(control.kind, control.kind))
        controls.append(replace(control, options=options, minimum=low, maximum=high,
                                active=active, value=spec if active else None))
    return FilterResult(matched, tuple(controls), unmatched)
