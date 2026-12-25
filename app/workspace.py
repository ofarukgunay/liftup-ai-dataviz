"""One selected table, one editable plan, and at most one pending LLM request."""

from copy import deepcopy
import json

from src.analytics import ComputedResult, PlanError, compute, cross_filter, llm_columns
from src.data.profiler import ColumnRole, TableProfile, update_column
from src.llm.parser import CHART_TYPES, PLAN_FIELDS, PlanResult, confirm_plan, suggest_plan
from src.viz import build_chart


class Workspace:
    def __init__(self, table: TableProfile):
        self.table = table
        self.plan = {"table_id": table.table_id, "data_version": table.data_version, "filters": {}}
        self.view = cross_filter(table, {})
        self.figure = None
        self.error = None
        self.pending: PlanResult | None = None
        self.query = ""
        self.revision = 0

    @property
    def row_count(self):
        return self.view.row_count if isinstance(self.view, ComputedResult) else len(self.view.data)

    def choices(self, field, plan=None):
        plan = self.plan if plan is None else plan
        kind = plan.get("chart_type")
        columns = [c for c in self.table.columns if not c.is_empty and not c.is_ambiguous]
        if field == "color":
            if kind == "pie":
                return []
            return [c.column_id for c in columns
                    if c.role not in (ColumnRole.MEASURE, ColumnRole.DATE)
                    and c.column_id not in (plan.get("group_by"), plan.get("measure"))]
        if field == "measure" or kind == "scatter":
            return [c.column_id for c in columns if c.allows_numeric_operations
                    and not (field == "measure" and kind == "scatter" and c.column_id == plan.get("group_by"))]
        if kind == "line":
            return [c.column_id for c in columns if c.role in (ColumnRole.DATE, ColumnRole.MEASURE)]
        return [c.column_id for c in columns if c.role != ColumnRole.MEASURE]

    def _apply(self, plan, *, proposal=False):
        """Publish a confirmed plan only if the entire operation succeeds."""
        self.pending = None
        self.error = None
        kind = plan.get("chart_type")
        op = plan.get("aggregation")
        complete = (kind and plan.get("group_by") and (op or kind in ("line", "scatter"))
                    and (op == "count" or plan.get("measure")))
        try:
            view = compute(self.table, plan) if complete else cross_filter(self.table, plan["filters"])
            figure = build_chart(view) if complete and not view.data.empty else None
        except PlanError as exc:
            self.error = str(exc)
            if proposal:
                return
            # Keep valid filter controls available even if the chart cannot be drawn.
            view = cross_filter(self.table, plan["filters"])
            figure = None
        self.plan, self.view, self.figure = plan, view, figure
        self.revision += 1

    def edit(self, field, value):
        plan = {**self.plan, field: value}
        if plan.get("chart_type") == "scatter":
            plan.pop("aggregation", None)
        if plan.get("aggregation") == "count":
            plan.pop("measure", None)
        for key in ("group_by", "measure", "color"):
            if plan.get(key) not in self.choices(key, plan):
                plan.pop(key, None)
        self._apply(plan)

    def set_filter(self, key, spec):
        filters = dict(self.plan["filters"])
        if spec is None:
            filters.pop(key, None)
        else:
            filters[key] = spec
        self.edit("filters", filters)

    def change_type(self, column, dtype):
        try:
            update_column(self.table, column, data_type=dtype)
        except ValueError as exc:
            self.error = str(exc)
            self.revision += 1
            self.pending = None
            return
        self.set_filter(column, None)

    def _query_plan(self):
        # Preserve manual-only selections locally. The parser has a narrower
        # vocabulary than the chart and filter engines.
        plan = deepcopy(self.plan)
        if plan.get("chart_type") not in CHART_TYPES:
            plan.pop("chart_type", None)
        plan["filters"] = {k: v for k, v in plan["filters"].items()
                           if v["kind"] in ("category", "date", "number", "boolean")}
        return plan

    def propose(self, text):
        self.query = text
        answer = suggest_plan(text, llm_columns(self.table), self._query_plan())
        self.pending = answer if answer.status in ("confirmation", "clarification") else None
        self.error = answer.message

    def cancel(self):
        self.pending = None
        self.query = ""
        self.error = None

    def clarify(self, answer):
        if self.pending and self.pending.status == "clarification":
            self.propose(json.dumps({
                "ilk_sorgu": self.query, "soru": self.pending.question,
                "secenekler": self.pending.options, "yanit": answer,
            }, ensure_ascii=False))

    def _merge(self, updated):
        # A deleted LLM filter must stay deleted. Keep only filters outside
        # the parser's scope when combining its answer with the manual plan.
        local = self.plan["filters"]
        hidden = {k: local[k] for k in local.keys() - self._query_plan()["filters"].keys()}
        # Keep source_id and any other transport metadata out of AnalysisPlan.
        # The selected profile supplies the authoritative table and version.
        changes = {k: updated[k] for k in PLAN_FIELDS if k in updated}
        plan = {**self.plan, **changes, "filters": {**hidden, **updated.get("filters", {})}}
        if plan.get("chart_type") == "pie":
            plan.pop("color", None)
        if plan.get("aggregation") == "count":
            plan.pop("measure", None)
        return plan

    def preview(self):
        return self._merge(self.pending.proposed_plan)

    def confirm(self, approved):
        pending, self.pending = self.pending, None
        if not pending or pending.status != "confirmation":
            return
        answer = confirm_plan(pending, llm_columns(self.table), self._query_plan(), approved=approved)
        self.error = answer.message
        if answer.status == "updated":
            self._apply(self._merge(answer.plan), proposal=True)
