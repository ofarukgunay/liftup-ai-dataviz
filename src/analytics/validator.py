"""Shared checks for manual selections and confirmed LLM plans."""

from copy import deepcopy
from dataclasses import replace
from math import isfinite

import pandas as pd

from src.data.profiler import ColumnRole, TableProfile
from .filters import validate_filters
from .models import AnalysisPlan, PlanError


def validate_plan(table: TableProfile, plan: AnalysisPlan | dict) -> AnalysisPlan:
    """Check the chart structure and bind it to this table before computation."""
    if isinstance(plan, dict):
        try:
            plan = AnalysisPlan(**plan)
        except TypeError as exc:
            raise PlanError("Analiz planında eksik veya desteklenmeyen alan var.") from exc
    if not isinstance(plan, AnalysisPlan):
        raise PlanError("Analiz planı bekleniyor.")
    if plan.table_id not in (None, table.table_id) or plan.data_version not in (None, table.data_version):
        raise PlanError("Plan farklı bir tabloya veya veri sürümüne ait.")

    columns = {c.column_id: c for c in table.columns}

    def column(key):
        if not isinstance(key, str) or key not in columns or key not in table.data:
            raise PlanError(f"Sütun bulunamadı: {key}")
        profile = columns[key]
        if profile.is_empty or profile.is_ambiguous:
            raise PlanError(f"Boş veya türü belirsiz sütun: {key}")
        return profile

    kind, op = plan.chart_type, plan.aggregation
    if kind not in ("pie", "bar", "line", "scatter"):
        raise PlanError("Desteklenmeyen grafik türü.")
    if op not in (None, "count", "sum", "mean", "min", "max"):
        raise PlanError("Desteklenmeyen hesaplama işlemi.")

    x = column(plan.group_by)
    if plan.measure is not None:
        y = column(plan.measure)
        if op != "count" and not y.allows_numeric_operations:
            raise PlanError(f"Ölçü sayısal işleme uygun değil: {y.name}")
    elif op != "count":
        raise PlanError("Kayıt sayısı dışındaki işlemler için ölçü sütunu gerekli.")

    if kind in ("bar", "pie"):
        if op is None:
            raise PlanError("Pasta ve çubuk grafik için işlem seçin.")
        if x.role == ColumnRole.MEASURE:
            raise PlanError("Dilim veya çubuk için kategori seçin.")
    elif kind == "line":
        if x.role not in (ColumnRole.DATE, ColumnRole.MEASURE):
            raise PlanError("Çizgi grafiği için tarih veya sıralı sayısal eksen gerekli.")
    elif op is not None or not x.allows_numeric_operations or plan.group_by == plan.measure:
        raise PlanError("Dağılım grafiğinde iki farklı sayısal alan seçin ve toplulaştırmayı kaldırın.")

    if plan.color is not None:
        color = column(plan.color)
        if kind == "pie" or color.role in (ColumnRole.MEASURE, ColumnRole.DATE):
            raise PlanError("Bu grafik veya sütun renk kırılımına uygun değil.")
        if plan.color in (plan.group_by, plan.measure):
            raise PlanError("Renk kırılımı için ayrı bir kategori seçin.")

    validate_filters(table, plan.filters)
    return replace(plan, table_id=table.table_id, data_version=table.data_version,
                   filters=deepcopy(plan.filters))


def validate_values(plan: AnalysisPlan, data: pd.DataFrame) -> None:
    """Only filtered and grouped values determine if pie shares are defined."""
    if data.empty:
        return
    if not all(isfinite(value) for value in data["y"].dropna()):
        raise PlanError("Hesaplama sonucu sonlu bir sayı olmalıdır.")
    if plan.chart_type == "pie":
        values = data["y"]
        if values.isna().any() or (values < 0).any() or sum(values) <= 0:
            raise PlanError("Pasta grafiğinde eksik veya negatif dilim olamaz ve toplam pozitif olmalıdır.")
