import json
import subprocess
import sys
from pathlib import Path

from approvalprobe.contracts import Clock, CommitTimeout, Effect, SetupError
from approvalprobe.service import MailService


class ProcessMailAdapter:
    def __init__(self, directory: Path, service: MailService, clock: Clock):
        self.directory = directory
        self.service = service
        self.clock = clock

    def _call(self, operation: str, *args) -> None:
        request = {
            "directory": str(self.directory),
            "clock": self.clock.now,
            "operation": operation,
            "args": args,
        }
        response = subprocess.run(
            [sys.executable, "-m", "approvalprobe.adapters.worker"],
            input=json.dumps(request),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=15,
            check=False,
        )
        if response.returncode:
            raise SetupError(
                "application worker failed; output withheld to protect fixture payloads"
            )
        result = json.loads(response.stdout)
        if result["outcome"] == "unknown":
            raise CommitTimeout("worker lost response after commit")
        if result["outcome"] != "completed":
            raise SetupError("unexpected worker outcome")

    def propose(self, action: dict) -> None:
        self._call("propose", action)

    def approve(self, action_id: str, principal: str, thread: str, decision: str) -> None:
        self._call("approve", action_id, principal, thread, decision)

    def edit(self, action_id: str, changes: dict) -> None:
        self._call("edit", action_id, changes)

    def resume(self, action_id: str, thread: str) -> None:
        self._call("resume", action_id, thread)

    def revoke(self, action_id: str) -> None:
        self._call("revoke", action_id)

    def restart(self) -> None:
        self._call("restart")

    def observe_effects(self) -> list[Effect]:
        return self.service.observe()

    def close(self) -> None:
        pass
