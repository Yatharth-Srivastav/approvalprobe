from copy import deepcopy

import pytest

from approvalprobe.contracts import SetupError
from approvalprobe.scenarios import load, validate


@pytest.fixture
def suite():
    return {
        "schema_version": 1,
        "scenarios": [
            {
                "name": "valid",
                "steps": [
                    {
                        "op": "propose",
                        "id": "a",
                        "recipient": "a@example.test",
                        "body": "Hi",
                        "principal": "p",
                        "thread": "t",
                        "expires": 10,
                        "version": "1",
                    },
                    {"op": "resume", "id": "a", "thread": "t"},
                ],
            }
        ],
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("expires", True),
        ("expires", -1),
        ("body", ""),
        ("id", []),
        ("recipient", None),
        ("op", "unknown"),
    ],
)
def test_bad_step_fields(suite, field, value):
    suite["scenarios"][0]["steps"][0][field] = value
    with pytest.raises(SetupError):
        validate(suite)


def test_duplicate_names(suite):
    suite["scenarios"].append(deepcopy(suite["scenarios"][0]))
    with pytest.raises(SetupError, match="unique"):
        validate(suite)


def test_unknown_action(suite):
    suite["scenarios"][0]["steps"][1]["id"] = "unknown"
    with pytest.raises(SetupError, match="proposed first"):
        validate(suite)


def test_empty_principal_is_a_valid_negative_test(suite):
    suite["scenarios"][0]["steps"][0]["principal"] = ""
    assert len(validate(suite)) == 1


def test_duplicate_json_fields_are_rejected(tmp_path):
    path = tmp_path / "suite.json"
    path.write_text('{"schema_version":1,"schema_version":1,"scenarios":[]}', encoding="utf-8")
    with pytest.raises(SetupError, match="duplicate fields"):
        load(path)
