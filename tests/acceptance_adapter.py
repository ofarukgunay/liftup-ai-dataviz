"""Drive the actual Streamlit screen. Only the language model transport is replaced."""

from copy import deepcopy
from datetime import date
from functools import partial
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]


def create_app(llm_enabled):
    return Screen(llm_enabled)


class Screen:
    def __init__(self, llm_enabled):
        self.llm_enabled = llm_enabled
        self.ui = AppTest.from_file(str(ROOT / "app/streamlit_app.py"), default_timeout=20)
        self.run()

    def run(self):
        self.ui.run()
        assert not self.ui.exception, [e.message for e in self.ui.exception]

    @property
    def workspace(self):
        return self.ui.session_state["workspace"]

    def upload(self, name, content):
        uploader = self.ui.get("file_uploader")[0]
        if uploader.value is not None:
            uploader.clear()
            self.run()
        self.ui.get("file_uploader")[0].upload(name, content)
        self.run()

    def load_sales(self):
        self.upload("satislar.csv", (ROOT / "data/sample/satislar.csv").read_bytes())

    def load_production(self):
        self.upload("uretim.csv", (ROOT / "data/sample/uretim.csv").read_bytes())

    def widget(self, elements, suffix):
        return next(w for w in elements if w.key and w.key.endswith("_" + suffix))

    def choose(self, field, value):
        self.widget(self.ui.selectbox, "cfg_" + field).select(value)
        self.run()

    def select_chart(self, value):
        self.choose("chart_type", value)

    def select_group(self, value):
        self.choose("group_by", value)

    def select_measure(self, value):
        self.choose("measure", value)

    def select_aggregation(self, value):
        self.choose("aggregation", value)

    def set_date(self, column, start, end):
        self.widget(self.ui.date_input, "date_" + column).set_value(
            (date.fromisoformat(start), date.fromisoformat(end))
        )
        self.run()

    def set_category(self, column, values):
        self.widget(self.ui.multiselect, "multi_select_" + column).set_value(values)
        self.run()

    def clear_filters(self):
        self.ui.button(key="clear_filters").click()
        self.run()

    def apply_query(self, text, planner, client):
        assert self.llm_enabled
        self.ui.text_input(key=f"query_{self.workspace.table.table_id}").set_value(text)
        self.run()
        with patch("app.workspace.suggest_plan", partial(planner, client=client)):
            self.ui.button(key="ask").click()
            self.run()

    def confirm_query(self):
        self.ui.button(key="approve").click()
        self.run()

    def plan(self):
        return deepcopy(self.workspace.plan)

    def has_graph(self):
        return bool(self.ui.get("plotly_chart"))

    def values(self):
        assert self.has_graph()
        trace = self.workspace.figure.data[0]
        return dict(zip(trace.labels, trace.values))

    def shares(self):
        trace = self.workspace.figure.data[0]
        return dict(zip(trace.labels, trace.customdata))

    def row_count(self):
        return self.workspace.row_count

    def filter_options(self, column):
        return self.widget(self.ui.multiselect, "multi_select_" + column).options

    def controls(self):
        return {ctrl.column_id for ctrl in self.workspace.view.controls}
