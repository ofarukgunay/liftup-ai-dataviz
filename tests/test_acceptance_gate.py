import ast
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    "case,expected_exit",
    [
        ("all_pass", 0), ("missing_adapter", 1), ("skipped", 1), ("xfail", 1),
        ("xpass", 1), ("deselected", 1), ("collect_only", 1),
    ],
)
def test_acceptance_gate_requires_all_scenarios_to_pass(tmp_path, case, expected_exit):
    source_dir = Path(__file__).parent
    (tmp_path / "conftest.py").write_text(
        (source_dir / "conftest.py").read_text(encoding="utf-8"), encoding="utf-8"
    )
    tree = ast.parse((source_dir / "test_scenarios.py").read_text(encoding="utf-8"))
    names = [node.name for node in tree.body if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")]
    assert len(names) == 9

    tests = ["import pytest\n"]
    for index, name in enumerate(names):
        if index == 0 and case in ("xfail", "xpass"):
            tests.append('@pytest.mark.xfail(reason="not implemented")\n')
        body = "pytest.skip('not ready')" if index == 0 and case == "skipped" else "assert acceptance_adapter"
        if index == 0 and case == "xfail":
            body = "assert False"
        tests.append(f"def {name}(acceptance_adapter):\n    {body}\n\n")
    (tmp_path / "test_scenarios.py").write_text("".join(tests), encoding="utf-8")
    if case != "missing_adapter":
        (tmp_path / "acceptance_adapter.py").write_text("", encoding="utf-8")

    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--require-acceptance"]
    if case == "deselected":
        command.extend(["-k", "test_01"])
    if case == "collect_only":
        command.append("--collect-only")
    env = os.environ.copy()
    env.pop("PYTEST_ADDOPTS", None)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run(command, cwd=tmp_path, env=env, text=True, capture_output=True, timeout=30)
    assert result.returncode == expected_exit, result.stdout + result.stderr
    if expected_exit:
        assert "Kabul" in result.stdout
