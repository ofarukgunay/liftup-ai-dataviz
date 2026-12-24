import json
from pathlib import Path

import pytest

from src.analytics import AnalysisPlan, compute
from src.data.loader import load_file
from src.data.profiler import profile_table
from src.viz import build_chart, update_style


@pytest.fixture
def sales():
    return profile_table(load_file(Path(__file__).resolve().parents[2] / "data/sample/satislar.csv"))


def test_pie_shares_and_restyling(sales):
    result = compute(sales, AnalysisPlan("pie", "urun", "adet", "sum"))
    figure = build_chart(result)
    trace = figure.data[0]
    assert trace.type == "pie"
    assert dict(zip(trace.labels, trace.values)) == {"Kalem": 54, "Defter": 20, "Ajanda": 15}
    assert list(trace.customdata) == pytest.approx(result.data["share"].tolist())
    update_style(figure, title="Ürünler", palette=["red", "blue"])
    assert figure.layout.title.text == "Ürünler"
    assert list(trace.marker.colors) == ["red", "blue", "red"]
    assert sum(trace.values) == 89


def test_bar_color_breakdown_and_legend(sales):
    result = compute(sales, AnalysisPlan("bar", "sehir", "adet", "sum", color="urun"))
    figure = build_chart(result)
    assert figure.layout.barmode == "group"
    assert all(trace.type == "bar" for trace in figure.data)
    traces = {trace.name: dict(zip(trace.x, trace.y)) for trace in figure.data}
    assert traces["Kalem"] == {"İstanbul": 24, "Ankara": 30}
    assert traces["Ajanda"] == {"Ankara": 6, "İzmir": 9}


@pytest.mark.parametrize("kind,x,mode", [
    ("scatter", "birim_fiyat", "markers"),
    ("line", "tarih", "lines+markers"),
])
def test_series_are_plot_ready(sales, kind, x, mode):
    result = compute(sales, AnalysisPlan(kind, x, "adet", color="sehir"))
    figure = build_chart(result, title="Örnek")
    assert len(figure.data) == 3
    assert all(trace.mode == mode for trace in figure.data)
    assert sum(len(trace.x) for trace in figure.data) == 6
    before = [(trace.x, trace.y) for trace in figure.data]
    update_style(figure, palette=["green"], title="Yeni")
    assert before == [(trace.x, trace.y) for trace in figure.data]
    assert all(trace.marker.color == "green" for trace in figure.data)
    assert json.loads(figure.to_json())["layout"]["title"]["text"] == "Yeni"


def test_empty_result_no_stale_graph(sales):
    plan = AnalysisPlan("pie", "urun", aggregation="count",
                        filters={"sehir": {"kind": "category", "values": ["Bursa"]}})
    figure = build_chart(compute(sales, plan))
    assert not figure.data
    assert figure.layout.annotations
