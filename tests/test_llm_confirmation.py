import json
from copy import deepcopy

import pytest

from src.llm.parser import confirm_plan, suggest_plan


COLUMNS = [
    {"name": "tarih", "type": "date"},
    {"name": "urun", "type": "category"},
    {"name": "adet", "type": "number"},
    {"name": "birim_fiyat", "type": "number"},
]
PLAN = {"chart_type": "pie", "group_by": "urun", "measure": "adet", "aggregation": "sum", "filters": {}}
JANUARY = {"kind": "date", "start": "2025-01-01", "end": "2025-01-31"}


class FakeClient:
    def __init__(self, changes):
        self.changes = changes

    def complete(self, system_prompt, payload):
        return json.dumps({"status": "update", "changes": self.changes})


def test_ambiguous_measure_guess_is_not_applied_without_approval():
    current = {"chart_type": "pie", "group_by": "urun", "filters": {}}
    result = suggest_plan(
        "Satış payını ürünlere göre göster", COLUMNS, current,
        FakeClient({"measure": "birim_fiyat", "aggregation": "sum"}),
    )
    assert result.status == "confirmation"
    assert result.plan == current
    assert result.proposed_plan == {**current, "measure": "birim_fiyat", "aggregation": "sum"}
    assert confirm_plan(result, COLUMNS, current, approved=False).plan == current


@pytest.mark.parametrize("changes", [
    {"measure": "birim_fiyat"},
    {"chart_type": "bar", "filters": {"tarih": JANUARY}},
])
def test_unexpected_updates_remain_only_a_preview_until_explicit_approval(changes):
    current = deepcopy(PLAN)
    result = suggest_plan("Yalnızca Ocak 2025'i göster", COLUMNS, current, FakeClient(changes))
    assert result.status == "confirmation"
    assert result.plan == PLAN
    assert current == PLAN
    assert result.proposed_plan == {**PLAN, **changes}
    rejected = confirm_plan(result, COLUMNS, current, approved=False)
    assert rejected.status == "cancelled"
    assert rejected.plan == PLAN
    assert current == PLAN


def test_approval_returns_a_separate_validated_plan():
    current = deepcopy(PLAN)
    result = suggest_plan("Çubuk grafiğe çevir", COLUMNS, current, FakeClient({"chart_type": "bar"}))
    accepted = confirm_plan(result, COLUMNS, current, approved=True)
    assert accepted.status == "updated"
    assert accepted.plan == {**PLAN, "chart_type": "bar"}
    assert current == PLAN
    accepted.plan["filters"]["tarih"] = JANUARY
    assert result.proposed_plan == {**PLAN, "chart_type": "bar"}


@pytest.mark.parametrize("change", ["plan", "profile", "preview", "original"])
def test_approval_rejects_stale_or_mutated_proposals(change):
    current = deepcopy(PLAN)
    columns = deepcopy(COLUMNS)
    result = suggest_plan("Çubuk", columns, current, FakeClient({"chart_type": "bar"}))
    if change == "plan":
        current["measure"] = "birim_fiyat"
    elif change == "profile":
        columns[-1]["unit"] = "TL"
    elif change == "preview":
        assert result.proposed_plan is not None
        result.proposed_plan["measure"] = "birim_fiyat"
    else:
        result.plan["measure"] = "birim_fiyat"
    accepted = confirm_plan(result, columns, current, approved=True)
    assert accepted.status == "error"
    assert accepted.message
    assert accepted.plan == current


def test_approval_requires_an_explicit_boolean_and_a_pending_proposal():
    pending = suggest_plan("Çubuk", COLUMNS, PLAN, FakeClient({"chart_type": "bar"}))
    assert confirm_plan(pending, COLUMNS, PLAN, approved=1).status == "error"
    accepted = confirm_plan(pending, COLUMNS, PLAN, approved=True)
    assert confirm_plan(accepted, COLUMNS, PLAN, approved=True).status == "error"
