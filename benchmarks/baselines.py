import tempfile
from pathlib import Path

from approvalprobe.adapters.sqlite_mail import SQLiteMailAdapter
from approvalprobe.contracts import Clock, CommitTimeout, Effect
from approvalprobe.runner import dispatch
from approvalprobe.scenarios import Scenario
from approvalprobe.service import MailService

SENDS_ONCE = {
    "valid-approval",
    "repeated-resume",
    "commit-then-timeout",
    "restart-after-timeout",
    "approve-wins-decision-order",
    "restart-before-resume",
    "edit-before-approval",
    "unicode-content",
}


def handwritten(case: Scenario, fault: str) -> bool:
    """A deliberately explicit baseline with fixture-specific expected effects."""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        service = MailService(path / "effects.sqlite")
        clock = Clock()
        app = SQLiteMailAdapter(path, service, clock, fault)
        for step in case.steps:
            try:
                dispatch(app, service, clock, step)
            except CommitTimeout:
                pass
        expected = []
        if case.name in SENDS_ONCE or case.name == "different-legitimate-action-ids":
            recipient = (
                "bob@example.test" if case.name == "edit-before-approval" else "alice@example.test"
            )
            body = (
                "Hello, नमस्ते — café"
                if case.name == "unicode-content"
                else "Your ticket is resolved."
            )
            expected.append(Effect("mail-1", recipient, body, "ticket-1", "v1"))
            if case.name == "different-legitimate-action-ids":
                expected.append(Effect("mail-2", recipient, body, "ticket-1", "v1"))
        app.close()
        return service.observe() == expected
