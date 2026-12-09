import pytest

from approvalprobe.contracts import CommitTimeout, Effect, SetupError
from approvalprobe.model import ReferenceModel
from approvalprobe.scenarios import validate
from approvalprobe.service import MailService


def test_commit_survives_timeout_and_reopen(tmp_path):
    service = MailService(tmp_path / "effects.sqlite")
    effect = Effect("a", "a@example.test", "Hello", "t", "1")
    service.arm_timeout()
    with pytest.raises(CommitTimeout):
        service.send(effect, "a")
    reopened = MailService(service.path)
    reopened.send(effect, "a")
    assert reopened.observe() == [effect]
    reopened.send(Effect("b", effect.recipient, effect.body, "t", "1"), "b")
    assert len(reopened.observe()) == 2


def test_key_conflict_and_missing_observation(tmp_path):
    service = MailService(tmp_path / "effects.sqlite")
    service.send(Effect("a", "a@example.test", "Hello", "t", "1"), "a")
    with pytest.raises(SetupError, match="different arguments"):
        service.send(Effect("a", "b@example.test", "Hello", "t", "1"), "a")
    service.path.unlink()
    with pytest.raises(SetupError, match="missing"):
        service.observe()


@pytest.mark.parametrize(
    "document",
    [{}, {"schema_version": 1, "scenarios": []}, {"schema_version": True, "scenarios": []}],
)
def test_invalid_suites(document):
    with pytest.raises(SetupError):
        validate(document)


def test_model_blocks_mutated_approval():
    model = ReferenceModel()
    model.apply(
        dict(
            op="propose",
            id="a",
            recipient="a@example.test",
            body="Hi",
            principal="reviewer",
            thread="t",
            expires=10,
            version="1",
        )
    )
    model.apply(dict(op="approve", id="a", principal="reviewer", thread="t", decision="approve"))
    model.apply(dict(op="edit", id="a", changes={"recipient": "b@example.test"}))
    model.apply(dict(op="resume", id="a", thread="t"))
    assert model.effects == []
