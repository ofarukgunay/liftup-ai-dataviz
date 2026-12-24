"""Section 5 acceptance scenarios; exercised against the real application adapter."""

import json
from copy import deepcopy

import pytest

from src.llm.parser import suggest_plan


JANUARY = {"kind": "date", "start": "2025-01-01", "end": "2025-01-31"}


class MockLLM:
    def __init__(self, changes):
        self.changes = changes

    def complete(self, system_prompt, payload):
        return json.dumps({"status": "update", "changes": self.changes})


def manual_sales(adapter):
    app = adapter.create_app(llm_enabled=False)
    app.load_sales()
    app.select_chart("pie")
    app.select_group("urun")
    app.select_measure("adet")
    app.select_aggregation("sum")
    return app


def query(app, text, changes):
    previous_plan = deepcopy(app.plan())
    had_graph = app.has_graph()
    previous_values = deepcopy(app.values()) if had_graph else None
    app.apply_query(text, planner=suggest_plan, client=MockLLM(changes))
    assert app.plan() == previous_plan
    assert app.has_graph() == had_graph
    if had_graph:
        assert app.values() == previous_values
    app.confirm_query()


def test_01_manual_mode_pie(acceptance_adapter):
    app = manual_sales(acceptance_adapter)
    assert app.values() == {"Kalem": 54, "Defter": 20, "Ajanda": 15}
    assert app.row_count() == 6


def test_02_manual_january(acceptance_adapter):
    app = manual_sales(acceptance_adapter)
    app.set_date("tarih", "2025-01-01", "2025-01-31")
    assert app.values() == {"Kalem": 30, "Defter": 20}
    assert app.shares() == pytest.approx({"Kalem": 0.6, "Defter": 0.4})
    assert app.row_count() == 3
    assert set(app.filter_options("urun")) == {"Kalem", "Defter"}


def test_03_clean_turkish_query(acceptance_adapter):
    app = acceptance_adapter.create_app(llm_enabled=True)
    app.load_sales()
    query(app, "Ocak 2025'te ürünlerin toplam satış adedi içindeki payını pasta grafikte göster",
          {"chart_type": "pie", "group_by": "urun", "measure": "adet", "aggregation": "sum", "filters": {"tarih": JANUARY}})
    assert app.values() == {"Kalem": 30, "Defter": 20}
    assert app.shares() == pytest.approx({"Kalem": 0.6, "Defter": 0.4})
    assert app.plan()["chart_type"] == "pie"
    assert app.plan()["filters"]["tarih"] == JANUARY
    assert app.row_count() == 3


def test_04_manual_pie_completed_by_query(acceptance_adapter):
    app = acceptance_adapter.create_app(llm_enabled=True)
    app.load_sales()
    app.select_chart("pie")
    query(app, "Satılan toplam adedi ürünlere göre dağıt", {"group_by": "urun", "measure": "adet", "aggregation": "sum"})
    assert {key: app.plan()[key] for key in ("chart_type", "group_by", "measure", "aggregation")} == {
        "chart_type": "pie", "group_by": "urun", "measure": "adet", "aggregation": "sum"}
    assert app.values() == {"Kalem": 54, "Defter": 20, "Ajanda": 15}


def test_05_followup_january_preserves_chart(acceptance_adapter):
    app = acceptance_adapter.create_app(llm_enabled=True)
    app.load_sales()
    app.select_chart("pie")
    query(app, "Satılan toplam adedi ürünlere göre dağıt", {"group_by": "urun", "measure": "adet", "aggregation": "sum"})
    query(app, "Yalnızca Ocak 2025'i göster", {"filters": {"tarih": JANUARY}})
    assert app.values() == {"Kalem": 30, "Defter": 20}
    assert app.plan()["chart_type"] == "pie"
    assert app.plan()["group_by"] == "urun"
    assert app.plan()["measure"] == "adet"
    assert app.plan()["aggregation"] == "sum"
    assert app.plan()["filters"]["tarih"] == JANUARY


def test_06_february(acceptance_adapter):
    app = manual_sales(acceptance_adapter)
    app.set_date("tarih", "2025-01-01", "2025-01-31")
    app.set_date("tarih", "2025-02-01", "2025-02-28")
    assert app.values() == {"Kalem": 24, "Ajanda": 15}
    assert set(app.filter_options("urun")) == {"Kalem", "Ajanda"}


def test_07_cross_filter_ankara(acceptance_adapter):
    app = manual_sales(acceptance_adapter)
    app.set_date("tarih", "2025-02-01", "2025-02-28")
    app.set_category("sehir", ["Ankara"])
    assert set(app.filter_options("urun")) == {"Ajanda"}
    assert set(app.filter_options("sehir")) == {"Ankara", "İstanbul", "İzmir"}
    assert app.values() == {"Ajanda": 6}


def test_08_clear_filters_preserves_graph_settings(acceptance_adapter):
    app = manual_sales(acceptance_adapter)
    app.set_date("tarih", "2025-02-01", "2025-02-28")
    app.set_category("sehir", ["Ankara"])
    before = {key: app.plan()[key] for key in ("chart_type", "group_by", "measure", "aggregation")}
    app.clear_filters()
    assert app.row_count() == 6
    assert app.values() == {"Kalem": 54, "Defter": 20, "Ajanda": 15}
    assert {key: app.plan()[key] for key in before} == before


def test_09_switch_to_production_resets_graph_and_controls(acceptance_adapter):
    app = manual_sales(acceptance_adapter)
    app.set_category("sehir", ["Ankara"])
    assert app.has_graph()
    app.load_production()
    assert {"hat", "vardiya", "tarih", "adet", "saat"} <= set(app.controls())
    assert not {"sehir", "urun", "birim_fiyat"} & set(app.controls())
    assert not app.has_graph()
    assert not app.plan().get("filters")