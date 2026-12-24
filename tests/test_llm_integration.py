"""Explicit opt-in: sends synthetic column metadata and a query to the configured endpoint."""

import os

import pytest

from src.llm.parser import confirm_plan, suggest_plan


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LLM_INTEGRATION") != "1",
    reason="Gerçek API testi açıkça etkinleştirilmedi.",
)

COLUMNS = [
    {"name": "tarih", "type": "date"},
    {"name": "sehir", "type": "category"},
    {"name": "urun", "type": "category"},
    {"name": "adet", "type": "number"},
    {"name": "ciro", "type": "number"},
]
JANUARY = {"kind": "date", "start": "2025-01-01", "end": "2025-01-31"}
BASE_PLAN = {"chart_type": "pie", "group_by": "urun", "measure": "adet", "aggregation": "sum", "filters": {}}


def approve(result, current):
    assert result.status == "confirmation", result.message or result.question
    assert result.plan == current
    confirmed = confirm_plan(result, COLUMNS, current, approved=True)
    assert confirmed.status == "updated", confirmed.message
    return confirmed


def test_real_model_turkish_query():
    result = suggest_plan("Ocak 2025'te ürünlerin toplam satış adedi içindeki payını pasta grafikte göster", COLUMNS, {})
    result = approve(result, {})
    assert result.plan["chart_type"] == "pie"
    assert result.plan["group_by"] == "urun"
    assert result.plan["measure"] == "adet"
    assert result.plan["aggregation"] == "sum"
    assert result.plan["filters"]["tarih"] == JANUARY


def test_real_model_preserves_manually_selected_chart():
    current = {"chart_type": "pie"}
    result = approve(suggest_plan("Satılan toplam adedi ürünlere göre dağıt", COLUMNS, current), current)
    assert {key: result.plan[key] for key in ("chart_type", "group_by", "measure", "aggregation")} == {
        "chart_type": "pie", "group_by": "urun", "measure": "adet", "aggregation": "sum"
    }


def test_real_model_followups_preserve_other_selections():
    current = {**BASE_PLAN, "filters": {"sehir": {"kind": "category", "values": ["Ankara"]}}}
    filtered = approve(suggest_plan("Yalnızca Ocak 2025'i göster", COLUMNS, current), current)
    assert filtered.plan == {**current, "filters": {**current["filters"], "tarih": JANUARY}}

    chart = approve(suggest_plan("Çubuk grafiğe çevir", COLUMNS, filtered.plan), filtered.plan)
    assert chart.plan == {**filtered.plan, "chart_type": "bar"}


def test_real_model_asks_about_ambiguous_sales_share():
    current = {"chart_type": "pie", "group_by": "urun", "filters": {}}
    result = suggest_plan("Satış payını ürünlere göre göster", COLUMNS, current)
    assert result.status == "clarification", result.message or str(result.plan)
    assert result.question and len(result.options) >= 2
    assert result.plan == current
