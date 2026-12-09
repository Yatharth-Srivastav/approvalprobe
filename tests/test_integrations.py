import importlib.util
from pathlib import Path

import pytest

from approvalprobe.runner import load_factory, run
from approvalprobe.scenarios import load

SUITE = Path(__file__).resolve().parents[1] / "examples/mail_approval/scenarios.json"


def test_real_process_recovery():
    cases, digest = load(SUITE)
    report = run(cases, load_factory("subprocess"), digest, "subprocess")
    assert report.exit_code == 0, report.to_dict()
    assert len(report.cases) == 24


@pytest.mark.skipif(
    importlib.util.find_spec("langgraph") is None,
    reason="optional LangGraph extra not installed; CI installs it",
)
def test_actual_langgraph_interrupts_and_sqlite_recovery():
    cases, digest = load(SUITE)
    report = run(cases, load_factory("langgraph"), digest, "langgraph")
    assert report.exit_code == 0, report.to_dict()
    assert len(report.cases) == 24
