"""Tests use the actual data profiler and a local, deterministic LLM response."""

import json
from pathlib import Path

import pandas as pd
import pytest

from src.data.loader import load_file
from src.data.profiler import profile_table
from src.llm.parser import confirm_plan, suggest_plan
from src.analytics import AnalysisPlan, PlanError, compute, cross_filter, llm_columns, validate_plan

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample"
JANUARY = {"kind": "date", "start": "2025-01-01", "end": "2025-01-31"}


@pytest.fixture
def sales():
    return profile_table(load_file(SAMPLE / "satislar.csv"))


def table(csv):
    return profile_table(load_file(csv.encode(), "test.csv"))


def category(*items):
    return {"kind": "category", "values": list(items)}


def controls(result):
    return {c.column_id: c for c in result.controls}


def test_manual_and_confirmed_llm_agree(sales):
    columns = llm_columns(sales)
    current = {"chart_type": "pie"}
    changes = dict(group_by="urun", measure="adet", aggregation="sum", filters={"tarih": JANUARY})

    class Client:
        def complete(self, prompt, payload):
            return json.dumps({"status": "update", "changes": changes})

    proposal = suggest_plan("Ocak ayında satış adetlerini ürüne göre göster", columns, current, Client())
    assert proposal.status == "confirmation"
    with pytest.raises(PlanError):
        compute(sales, proposal.plan)
    approved = confirm_plan(proposal, columns, current, approved=True)
    assert approved.status == "updated"
    result = compute(sales, approved.plan)
    manual = compute(sales, AnalysisPlan("pie", **changes))
    pd.testing.assert_frame_equal(result.data, manual.data)
    assert result.row_count == 3
    assert result.data.set_index("x")["y"].to_dict() == {"Kalem": 30, "Defter": 20}
    assert result.data.set_index("x")["share"].to_dict() == pytest.approx({"Kalem": .6, "Defter": .4})
    assert current == {"chart_type": "pie"}


@pytest.mark.parametrize("plan", [
    AnalysisPlan("pie", "yok", "adet", "sum"),
    AnalysisPlan("pie", "urun", "adet", "sum", color="sehir"),
    AnalysisPlan("bar", "sehir", "urun", "sum"),
    AnalysisPlan("bar", "urun", "adet", "sum", color="yok"),
    AnalysisPlan("bar", "urun", None, "mean"),
    AnalysisPlan("line", "sehir", "adet", "sum"),
    AnalysisPlan("scatter", "urun", "adet"),
    AnalysisPlan("scatter", "adet", "birim_fiyat", "sum"),
    AnalysisPlan("scatter", "adet", "adet"),
    AnalysisPlan("pie", "urun", "adet", "sum", table_id="old"),
    AnalysisPlan("bar", "urun", "adet", "sum", data_version="old"),
    {"chart_type": "bar", "group_by": "urun", "expression": "unsafe"},
])
def test_invalid_plans(sales, plan):
    with pytest.raises(PlanError):
        validate_plan(sales, plan)


@pytest.mark.parametrize("filters", [
    {"no_column": category("a")},
    {"sehir": {"kind": "number", "min": 0}},
    {"tarih": {"kind": "date", "start": "2025-02-30"}},
    {"adet": {"kind": "number", "max": float("inf")}},
    {"adet": {"kind": "number", "min": 5, "max": 4}},
    {"sehir": {"kind": "category", "values": []}},
])
def test_filter_validation(sales, filters):
    with pytest.raises(PlanError):
        compute(sales, AnalysisPlan("bar", "sehir", aggregation="count", filters=filters))


@pytest.mark.parametrize("values", ["a,4\nb,-2", "a,0\nb,0", "a,1\na,-1\nb,0"])
def test_invalid_pies(values):
    with pytest.raises(PlanError):
        compute(table("label,n\n" + values), AnalysisPlan("pie", "label", "n", "sum"))


def test_pie_checks_filtered_groups_not_original_table():
    profile = table("label,n\na,5\nb,-2\na,-1")
    result = compute(profile, AnalysisPlan("pie", "label", "n", "sum", {"label": category("a")}))
    assert result.data.iloc[0].to_dict() == {"x": "a", "y": 4, "share": 1.0}


def test_count_even_with_missing_measure():
    profile = table("label,n\na,1\na,\nb,2")
    for measure in [None, "n"]:
        result = compute(profile, AnalysisPlan("bar", "label", measure, "count"))
        assert result.data.set_index("x")["y"].to_dict() == {"a": 2, "b": 1}


def test_cross_filter_all_rows_or_and_and_self_exclusion(sales):
    original = sales.data.copy(deep=True)
    filters = {"sehir": category("Ankara"), "tarih": {"kind": "date", "start": "2025-02-01"}}
    result = compute(sales, AnalysisPlan("pie", "urun", "adet", "sum", filters))
    assert result.row_count == 1 and result.data["y"].tolist() == [6]
    options = controls(result)
    assert set(options["sehir"].options) == {"Ankara", "İstanbul", "İzmir"}
    assert options["urun"].options == ("Ajanda",)
    assert options["tarih"].minimum.month == 1
    filters["sehir"] = category("Ankara", "İzmir")
    assert cross_filter(sales, filters).data["adet"].tolist() == [6, 9]
    assert result.plan.filters["sehir"] == category("Ankara")
    assert len(cross_filter(sales, {}).data) == 6
    pd.testing.assert_frame_equal(original, sales.data)


def test_unmatched_selections_are_kept(sales):
    filters = {"tarih": JANUARY, "urun": category("Ajanda", "Defter")}
    result = compute(sales, AnalysisPlan("bar", "urun", "adet", "sum", filters))
    assert result.row_count == 2
    assert result.unmatched == {"urun": ("Ajanda",)}
    assert controls(result)["urun"].value == filters["urun"]
    filters["urun"] = category("Ajanda")
    empty = compute(sales, AnalysisPlan("pie", "urun", "adet", "sum", filters))
    assert empty.data.empty and empty.warnings and not empty.row_count
    assert set(empty.unmatched) == {"urun", "tarih"}
    assert controls(empty)["urun"].active


def test_inclusive_end_day_and_other_kinds():
    profile = table("t,n,flag,kod\n2025-01-31T23:59:59,1.2,Evet,001\n"
                    "2025-02-01T00:00:00,1.3,Hayır,002\n2025-01-02,,Hayır,003")
    filters = {"t": JANUARY, "n": {"kind": "number", "min": 1.2, "max": 1.2},
               "flag": {"kind": "boolean", "value": True}, "kod": {"kind": "search", "value": "001"}}
    assert cross_filter(profile, filters).data["kod"].tolist() == ["001"]
    only_nulls = {"n": {"kind": "missing", "value": "only_missing"}}
    assert cross_filter(profile, only_nulls).data["kod"].tolist() == ["003"]


@pytest.mark.parametrize("operation,value", [("sum", 36), ("mean", 18), ("min", 6), ("max", 30)])
def test_aggregates(sales, operation, value):
    result = compute(sales, AnalysisPlan("bar", "sehir", "adet", operation))
    assert result.data.set_index("x").at["Ankara", "y"] == value


def test_line_requires_operation_for_repeated_times():
    profile = profile_table(load_file(SAMPLE / "uretim.csv"))
    with pytest.raises(PlanError, match="birden çok"):
        compute(profile, AnalysisPlan("line", "tarih", "adet"))
    result = compute(profile, AnalysisPlan("line", "tarih", "adet", color="hat"))
    assert result.data["x"].tolist() == sorted(result.data["x"])
    assert len(result.data) == 10
