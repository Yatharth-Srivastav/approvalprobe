import argparse
import json
import os
import platform
import sqlite3
import time
from contextlib import closing
from importlib.metadata import version
from pathlib import Path

from approvalprobe.adapters.sqlite_mail import FAULTS, SQLiteMailAdapter
from approvalprobe.runner import load_factory, run
from approvalprobe.scenarios import load

from .baselines import handwritten


class RestartBeforeSend(SQLiteMailAdapter):
    def resume(self, action_id, thread):
        self.restart()
        super().resume(action_id, thread)


def sqlite_wal(path, service, clock):
    app = SQLiteMailAdapter(path, service, clock)
    with closing(sqlite3.connect(app.path)) as db:
        db.execute("PRAGMA journal_mode=WAL")
    return app


def service_wal(path, service, clock):
    with closing(service.connect()) as db:
        db.execute("PRAGMA journal_mode=WAL")
    return SQLiteMailAdapter(path, service, clock)


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the frozen synthetic lifecycle corpus")
    parser.add_argument("--output", type=Path, default=Path("reports/benchmark.json"))
    args = parser.parse_args()
    started = time.perf_counter()
    cases, digest = load(Path(__file__).parent / "fixtures/lifecycle.json")
    mutants = {}
    baseline_happy = {}
    baseline_lifecycle = {}
    for fault in FAULTS:
        report = run(cases, load_factory("sqlite", fault), digest, "sqlite")
        mutants[fault] = report.to_dict()
        baseline_happy[fault] = any(not handwritten(c, fault) for c in cases[:2])
        baseline_lifecycle[fault] = any(not handwritten(c, fault) for c in cases)
    configurations = {
        "sqlite-default": load_factory("sqlite"),
        "sqlite-application-wal": sqlite_wal,
        "sqlite-service-wal": service_wal,
        "sqlite-reopen-before-send": RestartBeforeSend,
        "fresh-process-per-operation": load_factory("subprocess"),
        "langgraph-sqlite-checkpointer": load_factory("langgraph"),
    }
    controls = {
        name: run(cases, factory, digest, name).to_dict()
        for name, factory in configurations.items()
    }
    baseline_controls_pass = all(handwritten(c, "none") for c in cases)
    result = {
        "schema_version": 1,
        "fixture_digest": digest,
        "scenario_count": len(cases),
        "seeded_fault_classes": len(FAULTS),
        "correct_configurations": len(controls),
        "note": "Six configurations share application code; not six independent implementations.",
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu": platform.processor(),
            "logical_cpus": os.cpu_count(),
            "langgraph": version("langgraph"),
            "sqlite_checkpointer": version("langgraph-checkpoint-sqlite"),
        },
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "mutants": mutants,
        "controls": controls,
        "baselines": {
            "happy_path_detected": baseline_happy,
            "handwritten_lifecycle_detected": baseline_lifecycle,
            "handwritten_correct_controls_pass": baseline_controls_pass,
            "competitor_package": "not evaluated",
            "integration_minutes": "not measured",
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    detected = sum(r["exit_code"] == 1 for r in mutants.values())
    failed_controls = sum(c["status"] != "PASS" for r in controls.values() for c in r["cases"])
    print(f"Seeded fault classes detected: {detected}/{len(FAULTS)}")
    print(
        f"Correct configurations: {len(controls)} x {len(cases)} scenarios; "
        f"non-passing cases: {failed_controls}"
    )
    print(f"Handwritten lifecycle baseline: {sum(baseline_lifecycle.values())}/{len(FAULTS)}")
    print(f"Evidence: {args.output}")
    return int(detected != len(FAULTS) or failed_controls != 0 or not baseline_controls_pass)


if __name__ == "__main__":
    raise SystemExit(main())
