import importlib
import platform
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import __version__
from .contracts import Adapter, Clock, CommitTimeout, Effect, SetupError, Unsupported
from .model import ReferenceModel
from .scenarios import Scenario
from .service import MailService

Factory = Callable[[Path, MailService, Clock], Adapter]


@dataclass
class CaseResult:
    name: str
    status: str
    message: str
    steps_executed: int = 0
    expected_count: int = 0
    observed_count: int = 0
    events: list[dict] = field(default_factory=list)


@dataclass
class Report:
    cases: list[CaseResult]
    fixture_digest: str
    adapter: str
    commit: str
    schema_version: int = 1
    package_version: str = __version__
    python: str = platform.python_version()
    platform: str = platform.platform()
    clock: str = "virtual seconds, starts at 0 per scenario"
    schedule: str = "fixture order; no random scheduling"

    @property
    def exit_code(self) -> int:
        if not self.cases or any(c.status in {"ERROR", "UNSUPPORTED"} for c in self.cases):
            return 2
        return int(any(c.status == "FAIL" for c in self.cases))

    def to_dict(self) -> dict:
        return {**asdict(self), "exit_code": self.exit_code}


def load_factory(spec: str, fault: str = "none") -> Factory:
    if spec == "sqlite":
        from .adapters.sqlite_mail import SQLiteMailAdapter

        return lambda path, service, clock: SQLiteMailAdapter(path, service, clock, fault)
    if fault != "none":
        raise SetupError("seeded faults are available only with the sqlite demo adapter")
    if spec == "langgraph":
        try:
            from .adapters.langgraph_mail import LangGraphMailAdapter
        except ImportError as exc:
            raise SetupError(
                "LangGraph dependencies unavailable; install .[langgraph] and check native "
                "dependency compatibility or operating-system application controls"
            ) from exc
        return LangGraphMailAdapter
    if spec == "subprocess":
        from .adapters.process_mail import ProcessMailAdapter

        return ProcessMailAdapter
    try:
        module, attribute = spec.split(":", 1)
        factory = getattr(importlib.import_module(module), attribute)
        if not callable(factory):
            raise TypeError
        return factory
    except (ValueError, ImportError, AttributeError, TypeError) as exc:
        raise SetupError("adapter must be sqlite, subprocess, langgraph or module:factory") from exc


def _observe(adapter: Adapter, service: MailService) -> list[Effect]:
    observed = adapter.observe_effects()
    if not isinstance(observed, list) or any(not isinstance(e, Effect) for e in observed):
        raise SetupError("adapter must return a list of independently observed Effect objects")
    # The demo service is a second witness: an adapter cannot hide committed fake sends.
    if observed != service.observe():
        raise SetupError("adapter observation disagrees with protected service ledger")
    return observed


def run_case(scenario: Scenario, factory: Factory) -> CaseResult:
    result = CaseResult(scenario.name, "PASS", "all observed effects match the contract")
    with tempfile.TemporaryDirectory(prefix="approvalprobe-") as directory:
        path = Path(directory)
        service = MailService(path / "effects.sqlite")
        clock = Clock()
        model = ReferenceModel()
        adapter = None
        try:
            adapter = factory(path, service, clock)
            if _observe(adapter, service):
                raise SetupError("service must be empty at the start of a scenario")
            for index, step in enumerate(scenario.steps):
                result.steps_executed = index + 1
                model.apply(step)
                event = {"step": index + 1, "operation": step["op"], "outcome": "completed"}
                try:
                    dispatch(adapter, service, clock, step)
                except CommitTimeout:
                    if step["op"] != "resume":
                        raise SetupError("commit timeout outside resume") from None
                    event["outcome"] = "unknown-to-application"
                result.events.append(event)
                effects = _observe(adapter, service)
                result.expected_count = len(model.effects)
                result.observed_count = len(effects)
                if effects != model.effects:
                    result.status = "FAIL"
                    result.message = (
                        f"effect mismatch after step {index + 1} ({step['op']}): "
                        f"expected {len(model.effects)}, observed {len(effects)}; "
                        "count, order or approved arguments differ"
                    )
                    break
        except Unsupported:
            result.status, result.message = "UNSUPPORTED", "adapter cannot exercise this boundary"
        except Exception as exc:
            result.status = "ERROR"
            result.message = (
                f"setup/adapter failure ({type(exc).__name__}); inspect adapter locally"
            )
        finally:
            if adapter is not None:
                try:
                    adapter.close()
                except Exception as exc:
                    result.status = "ERROR"
                    result.message = f"adapter cleanup failed ({type(exc).__name__})"
    return result


def dispatch(adapter: Adapter, service: MailService, clock: Clock, step: dict) -> None:
    match step["op"]:
        case "propose":
            adapter.propose({key: value for key, value in step.items() if key != "op"})
        case "approve":
            adapter.approve(step["id"], step["principal"], step["thread"], step["decision"])
        case "edit":
            adapter.edit(step["id"], step["changes"])
        case "resume":
            adapter.resume(step["id"], step["thread"])
        case "revoke":
            adapter.revoke(step["id"])
        case "restart":
            adapter.restart()
        case "advance":
            clock.now += step["seconds"]
        case "timeout":
            service.arm_timeout()
        case _:
            raise SetupError("unknown scenario operation")


def run(scenarios: list[Scenario], factory: Factory, digest: str, adapter: str) -> Report:
    if not scenarios:
        raise SetupError("cannot run an empty suite")
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5, check=True
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = "unavailable"
    return Report([run_case(case, factory) for case in scenarios], digest, adapter, commit)
