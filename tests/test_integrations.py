import importlib.util
from pathlib import Path

import pytest

from approvalprobe.runner import load_factory, run
from approvalprobe.scenarios import Scenario, load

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


@pytest.mark.parametrize("adapter", ["sqlite", "subprocess", "langgraph"])
def test_restoring_approved_arguments_after_denied_attempt(adapter):
    if adapter == "langgraph" and importlib.util.find_spec("langgraph") is None:
        pytest.skip("optional LangGraph extra not installed; CI installs it")
    cases, digest = load(SUITE)
    original = cases[0].steps
    case = Scenario(
        "restore-approved-arguments",
        [
            *original[:2],
            {"op": "edit", "id": "mail-1", "changes": {"recipient": "bob@example.test"}},
            original[-1],
            {"op": "edit", "id": "mail-1", "changes": {"recipient": "alice@example.test"}},
            original[-1],
        ],
    )
    report = run([case], load_factory(adapter), digest, adapter)
    assert report.exit_code == 0, report.to_dict()
    assert report.cases[0].observed_count == 1
