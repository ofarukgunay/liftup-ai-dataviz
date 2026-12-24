import importlib.util
from pathlib import Path

import pytest


ACCEPTANCE_TESTS = frozenset({
    "test_01_manual_mode_pie",
    "test_02_manual_january",
    "test_03_clean_turkish_query",
    "test_04_manual_pie_completed_by_query",
    "test_05_followup_january_preserves_chart",
    "test_06_february",
    "test_07_cross_filter_ankara",
    "test_08_clear_filters_preserves_graph_settings",
    "test_09_switch_to_production_resets_graph_and_controls",
})


def pytest_addoption(parser):
    parser.addoption(
        "--require-acceptance",
        action="store_true",
        help="Dokuz kabul senaryosunun tamamının atlanmadan geçmesini zorunlu tut.",
    )


def pytest_configure(config):
    if config.getoption("--require-acceptance"):
        config.pluginmanager.register(AcceptanceGate(), "acceptance-gate")


class AcceptanceGate:
    def __init__(self):
        self.items = []
        self.reports = {}

    def pytest_collection_finish(self, session):
        scenario_file = Path(__file__).with_name("test_scenarios.py").resolve()
        self.items = [item for item in session.items if item.path.resolve() == scenario_file]

    def pytest_runtest_logreport(self, report):
        self.reports.setdefault(report.nodeid, {})[report.when] = (
            report.passed and not hasattr(report, "wasxfail")
        )

    def pytest_sessionfinish(self, session, exitstatus):
        names = [item.name for item in self.items]
        complete_selection = len(names) == len(ACCEPTANCE_TESTS) and set(names) == ACCEPTANCE_TESTS
        passed = sum(
            all(self.reports.get(item.nodeid, {}).get(phase, False) for phase in ("setup", "call", "teardown"))
            for item in self.items if item.name in ACCEPTANCE_TESTS
        )
        if not complete_selection or passed != len(ACCEPTANCE_TESTS):
            reporter = session.config.pluginmanager.get_plugin("terminalreporter")
            if reporter is not None:
                reporter.write_sep(
                    "!",
                    f"Kabul başarısız: {passed}/9 senaryo geçti; dokuz senaryonun tamamı seçilmeli ve atlanmamalı.",
                    red=True,
                )
            if exitstatus in (pytest.ExitCode.OK, pytest.ExitCode.NO_TESTS_COLLECTED):
                session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.fixture
def acceptance_adapter():
    path = Path(__file__).with_name("acceptance_adapter.py")
    if not path.exists():
        pytest.skip("Uygulama bileşenleri ve tests/acceptance_adapter.py henüz hazır değil.")
    spec = importlib.util.spec_from_file_location("acceptance_adapter", path)
    if spec is None or spec.loader is None:
        pytest.fail("Kabul testi adaptörü yüklenemedi.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
