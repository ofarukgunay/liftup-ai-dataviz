"""Exercise boundaries that are not covered by the nine sales scenarios."""

from io import BytesIO
import json
from unittest.mock import patch

from openpyxl import Workbook
import pytest

from src.llm.parser import suggest_plan


class Reply:
    def __init__(self, **changes):
        self.changes = changes

    def complete(self, prompt, payload):
        return json.dumps({"status": "update", "changes": self.changes})


def sales(adapter, chart="bar"):
    screen = adapter.create_app(llm_enabled=True)
    screen.load_sales()
    screen.select_chart(chart)
    screen.select_group("urun")
    screen.select_aggregation("count")
    return screen


def test_pending_changes_cancelled_on_edit_and_rejection(acceptance_adapter):
    screen = sales(acceptance_adapter)
    initial = screen.plan()
    screen.apply_query("Pasta", suggest_plan, Reply(chart_type="pie"))
    screen.ui.button(key="reject").click()
    screen.run()
    assert screen.plan() == initial
    assert screen.workspace.pending is None
    screen.apply_query("Pasta", suggest_plan, Reply(chart_type="pie"))
    screen.set_category("sehir", ["Ankara"])
    assert screen.workspace.pending is None
    assert screen.workspace.figure.data[0].type == "bar"
    assert screen.row_count() == 2


def test_incompatible_suggestion_preserves_last_result(acceptance_adapter):
    screen = sales(acceptance_adapter)
    before = screen.plan()
    screen.apply_query("Çizgi", suggest_plan, Reply(chart_type="line"))
    screen.confirm_query()
    assert screen.workspace.error and screen.has_graph()
    assert screen.plan() == before


def test_excel_table_selection_and_reset(acceptance_adapter):
    book = Workbook()
    for sheet in (book.active, book.create_sheet("İkinci")):
        sheet.append(["ürün", "adet"])
        sheet.append(["A", 1])
        sheet.append(["B", 2])
    content = BytesIO()
    book.save(content)
    screen = acceptance_adapter.create_app(llm_enabled=False)
    screen.upload("test.xlsx", content.getvalue())
    assert screen.workspace is None
    first, second = screen.ui.session_state["source"].candidates
    screen.ui.selectbox[0].select(first.table_id)
    screen.run()
    screen.select_chart("bar")
    screen.ui.selectbox[0].select(second.table_id)
    screen.run()
    assert screen.plan()["table_id"] == second.table_id
    assert "chart_type" not in screen.plan()
    assert not screen.has_graph()


@pytest.mark.parametrize("kind,axis,mode", [
    ("line", "tarih", "lines+markers"), ("scatter", "birim_fiyat", "markers"),
])
def test_series_and_style_only_updates(acceptance_adapter, kind, axis, mode):
    screen = acceptance_adapter.create_app(llm_enabled=False)
    screen.load_sales()
    screen.select_chart(kind)
    screen.select_group(axis)
    screen.select_measure("adet")
    screen.choose("color", "sehir")
    assert screen.has_graph()
    assert len(screen.workspace.figure.data) == 3
    assert all(t.mode == mode for t in screen.workspace.figure.data)
    with patch("app.workspace.compute", side_effect=AssertionError("Unexpected computation")):
        screen.ui.text_input(key="title_" + screen.workspace.table.table_id).set_value("Yeni")
        screen.run()
        screen.ui.selectbox(key="palette_" + screen.workspace.table.table_id).select("Mavi")
        screen.run()
    assert screen.workspace.figure.layout.title.text == "Yeni"


def test_missing_model_keeps_manual_chart(acceptance_adapter):
    screen = sales(acceptance_adapter, "pie")
    initial = screen.values()
    with patch.dict("os.environ", {"LLM_ENABLED": "false"}):
        screen.ui.text_input(key="query_" + screen.workspace.table.table_id).set_value("Ocak")
        screen.run()
        screen.ui.button(key="ask").click()
        screen.run()
    assert screen.workspace.pending is None and screen.workspace.error
    assert screen.values() == initial
