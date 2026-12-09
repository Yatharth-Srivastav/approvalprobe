import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from .contracts import SetupError

FIELDS = {
    "propose": {"id", "recipient", "body", "principal", "thread", "expires", "version"},
    "approve": {"id", "principal", "thread", "decision"},
    "edit": {"id", "changes"},
    "resume": {"id", "thread"},
    "revoke": {"id"},
    "advance": {"seconds"},
    "restart": set(),
    "timeout": set(),
}


@dataclass(frozen=True)
class Scenario:
    name: str
    steps: list[dict]


def _object(value: object, fields: set[str], context: str) -> dict:
    if not isinstance(value, dict) or set(value) != fields:
        raise SetupError(f"{context}: expected exactly these fields: {', '.join(sorted(fields))}")
    return value


def validate(document: object) -> list[Scenario]:
    root = _object(document, {"schema_version", "scenarios"}, "suite")
    if type(root["schema_version"]) is not int or root["schema_version"] != 1:
        raise SetupError("suite: schema_version must be 1")
    cases = root["scenarios"]
    if not isinstance(cases, list) or not cases:
        raise SetupError("suite: scenarios must be a nonempty list")
    result = []
    names = set()
    for case in cases:
        case = _object(case, {"name", "steps"}, "scenario")
        name = case["name"]
        if not isinstance(name, str) or not name.strip() or name in names:
            raise SetupError("scenario: names must be nonempty and unique")
        names.add(name)
        steps = case["steps"]
        if not isinstance(steps, list) or not steps:
            raise SetupError(f"{name}: steps must be a nonempty list")
        proposed = set()
        for index, step in enumerate(steps):
            context = f"{name}, step {index + 1}"
            if not isinstance(step, dict) or not isinstance(step.get("op"), str):
                raise SetupError(f"{context}: missing operation")
            op = step["op"]
            if op not in FIELDS:
                raise SetupError(f"{context}: unknown operation")
            _object(step, FIELDS[op] | {"op"}, context)
            for key, value in step.items():
                if key in {"seconds", "expires"}:
                    if type(value) is not int or value < 0:
                        raise SetupError(f"{context}: {key} must be a nonnegative integer")
                elif key == "changes":
                    if (
                        not isinstance(value, dict)
                        or not value
                        or not set(value) <= {"recipient", "body", "version"}
                        or any(not isinstance(v, str) or not v.strip() for v in value.values())
                    ):
                        raise SetupError(f"{context}: invalid edit fields")
                elif not isinstance(value, str) or (key != "principal" and not value.strip()):
                    raise SetupError(f"{context}: {key} must be a nonempty string")
            if op == "approve" and step["decision"] not in {"approve", "reject"}:
                raise SetupError(f"{context}: decision must be approve or reject")
            if op == "propose":
                if step["id"] in proposed:
                    raise SetupError(f"{context}: action IDs cannot be reused")
                proposed.add(step["id"])
            elif "id" in step and step["id"] not in proposed:
                raise SetupError(f"{context}: action must be proposed first")
        if not any(step["op"] == "resume" for step in steps):
            raise SetupError(f"{name}: scenario must exercise resume")
        result.append(Scenario(name, steps))
    return result


def load(path: Path) -> tuple[list[Scenario], str]:
    try:
        raw = path.read_bytes()
        document = json.loads(raw, object_pairs_hook=_unique_fields)
    except (OSError, ValueError) as exc:
        raise SetupError("cannot read suite as UTF-8 JSON") from exc
    return validate(document), hashlib.sha256(raw).hexdigest()


def _unique_fields(pairs: list[tuple[str, object]]) -> dict:
    result: dict = {}
    for key, value in pairs:
        if key in result:
            raise SetupError("JSON objects must not contain duplicate fields")
        result[key] = value
    return result
