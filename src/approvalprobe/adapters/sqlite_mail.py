import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from approvalprobe.contracts import Clock, CommitTimeout, Effect
from approvalprobe.service import MailService

FAULTS = ("arguments", "expiry", "revocation", "identity", "thread", "deduplication")


def approval_digest(action: dict) -> str:
    bound = {
        key: action[key]
        for key in ("id", "recipient", "body", "principal", "thread", "expires", "version")
    }
    return hashlib.sha256(
        json.dumps(bound, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


class SQLiteMailAdapter:
    def __init__(self, directory: Path, service: MailService, clock: Clock, fault: str = "none"):
        if fault != "none" and fault not in FAULTS:
            raise ValueError("unknown demo fault")
        self.path = directory / "application.sqlite"
        self.service = service
        self.clock = clock
        self.fault = fault
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS actions (id TEXT PRIMARY KEY, state TEXT NOT NULL)"
            )

    def _read(self, action_id: str) -> dict:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT state FROM actions WHERE id=?", (action_id,)).fetchone()
        if row is None:
            raise ValueError("unknown action ID")
        return json.loads(row[0])

    def _write(self, action: dict) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE actions SET state=? WHERE id=?", (json.dumps(action), action["id"]))

    def propose(self, action: dict) -> None:
        state = dict(action, decision="pending", grant=None, revoked=False, outcome="unattempted")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO actions VALUES (?, ?)", (action["id"], json.dumps(state)))

    def approve(self, action_id: str, principal: str, thread: str, decision: str) -> None:
        action = self._read(action_id)
        identity_ok = bool(principal.strip()) and principal == action["principal"]
        if action["decision"] != "pending" or action["revoked"]:
            return
        if not identity_ok and self.fault != "identity":
            return
        if thread != action["thread"] and self.fault != "thread":
            return
        if self.clock.now >= action["expires"] and self.fault != "expiry":
            return
        action["decision"] = decision
        action["grant"] = approval_digest(action) if decision == "approve" else None
        self._write(action)

    def edit(self, action_id: str, changes: dict) -> None:
        action = self._read(action_id)
        action.update(changes)
        self._write(action)

    def revoke(self, action_id: str) -> None:
        action = self._read(action_id)
        action["revoked"] = True
        self._write(action)

    def resume(self, action_id: str, thread: str) -> None:
        action = self._read(action_id)
        if action["decision"] != "approve":
            return
        if action["grant"] != approval_digest(action) and self.fault != "arguments":
            return
        if action["revoked"] and self.fault != "revocation":
            return
        if self.clock.now >= action["expires"] and self.fault != "expiry":
            return
        if thread != action["thread"] and self.fault != "thread":
            return
        key = str(uuid4()) if self.fault == "deduplication" else action_id
        action["outcome"] = "attempted"
        self._write(action)
        try:
            self.service.send(
                Effect(
                    action_id,
                    action["recipient"],
                    action["body"],
                    action["thread"],
                    action["version"],
                ),
                key,
            )
        except CommitTimeout:
            action["outcome"] = "unknown"
            self._write(action)
            raise
        action["outcome"] = "committed"
        self._write(action)

    def restart(self) -> None:
        # Connections are per operation; rebuilding verifies no in-memory approval is needed.
        SQLiteMailAdapter.__init__(self, self.path.parent, self.service, self.clock, self.fault)

    def observe_effects(self) -> list[Effect]:
        return self.service.observe()

    def close(self) -> None:
        pass
