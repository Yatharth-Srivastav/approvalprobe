from pathlib import Path
from xml.etree.ElementTree import fromstring

import pytest

from approvalprobe.adapters.sqlite_mail import FAULTS, SQLiteMailAdapter
from approvalprobe.cli import main
from approvalprobe.contracts import SetupError, Unsupported
from approvalprobe.report import render
from approvalprobe.runner import load_factory, run, run_case
from approvalprobe.scenarios import load

SUITE = Path(__file__).resolve().parents[1] / "examples/mail_approval/scenarios.json"


@pytest.fixture
def cases():
    return load(SUITE)[0]


def test_correct_suite(cases):
    report = run(cases, load_factory("sqlite"), "digest", "sqlite")
    assert report.exit_code == 0
    assert len(report.cases) == 24
    assert all(case.status == "PASS" for case in report.cases)


@pytest.mark.parametrize("fault", FAULTS)
def test_each_mutant_is_detected(cases, fault):
    report = run(cases, load_factory("sqlite", fault), "digest", "sqlite")
    assert report.exit_code == 1
    assert any(case.status == "FAIL" for case in report.cases)
    assert not any(case.status == "ERROR" for case in report.cases)


def test_unsupported_is_not_success(cases):
    class Limited(SQLiteMailAdapter):
        def resume(self, action_id, thread):
            raise Unsupported

    report = run(cases[:1], Limited, "digest", "limited")
    assert report.exit_code == 2
    assert report.cases[0].status == "UNSUPPORTED"
    assert fromstring(render(report, "junit")).find("testcase/skipped") is not None


@pytest.mark.parametrize("observation", [None, {}, ["not an effect"]])
def test_bad_observer_is_setup_error(cases, observation):
    class Blind(SQLiteMailAdapter):
        def observe_effects(self):
            return observation

    assert run_case(cases[0], Blind).status == "ERROR"


def test_observer_cannot_hide_commits(cases):
    class Liar(SQLiteMailAdapter):
        def observe_effects(self):
            return []

    assert run_case(cases[0], Liar).status == "ERROR"


def test_empty_suite_rejected():
    with pytest.raises(SetupError):
        run([], load_factory("sqlite"), "digest", "sqlite")


def test_adapter_error_does_not_leak_payload(cases):
    def broken(*args):
        raise RuntimeError("sensitive-message-body")

    report = run(cases[:1], broken, "digest", "broken")
    assert report.exit_code == 2
    for format in ("text", "json", "junit"):
        assert "sensitive-message-body" not in render(report, format)


def test_reports_and_cli(capsys, tmp_path):
    assert main(["run", str(SUITE), "--fault", "arguments"]) == 1
    output = capsys.readouterr().out
    assert "FAIL" in output and "changed-recipient" in output
    assert "bob@example.test" not in output
    path = tmp_path / "results.xml"
    assert main(["run", str(SUITE), "--format", "junit", "--output", str(path)]) == 0
    assert fromstring(path.read_text()).get("tests") == "24"
    assert main(["run", str(tmp_path / "missing.json")]) == 2
    assert main(["run", str(SUITE), "--output", str(SUITE)]) == 2


def test_xml_escapes_scenario_names(cases):
    report = run(cases[:1], load_factory("sqlite"), "digest", "sqlite")
    report.cases[0].name = '<script>&"\x1b\ufffe'
    root = fromstring(render(report, "junit"))
    assert root.find("testcase").get("name") == '<script>&"??'


def test_timeout_recorded_as_unknown(cases):
    result = run_case(
        next(c for c in cases if c.name == "commit-then-timeout"), load_factory("sqlite")
    )
    assert result.status == "PASS"
    assert result.observed_count == 1
    assert any(e["outcome"] == "unknown-to-application" for e in result.events)
