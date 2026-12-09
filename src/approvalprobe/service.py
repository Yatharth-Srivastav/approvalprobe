import sqlite3
from contextlib import closing
from pathlib import Path

from .contracts import CommitTimeout, Effect, SetupError


class MailService:
    def __init__(self, path: Path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS metadata (schema_version INTEGER NOT NULL)")
            if not db.execute("SELECT * FROM metadata").fetchall():
                db.execute("INSERT INTO metadata VALUES (1)")
            if db.execute("SELECT * FROM metadata").fetchall() != [(1,)]:
                raise SetupError("unsupported service ledger schema")
            db.execute(
                "CREATE TABLE IF NOT EXISTS effects ("
                "sequence INTEGER PRIMARY KEY, request_key TEXT UNIQUE NOT NULL, "
                "action_id TEXT NOT NULL, recipient TEXT NOT NULL, body TEXT NOT NULL, "
                "thread TEXT NOT NULL, version TEXT NOT NULL)"
            )
            db.execute("CREATE TABLE IF NOT EXISTS faults (name TEXT PRIMARY KEY)")

    def connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=5)

    def arm_timeout(self) -> None:
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO faults VALUES ('commit-timeout')")

    def send(self, effect: Effect, request_key: str) -> None:
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute(
                "SELECT action_id, recipient, body, thread, version FROM effects "
                "WHERE request_key=?",
                (request_key,),
            ).fetchone()
            fields = (
                effect.action_id,
                effect.recipient,
                effect.body,
                effect.thread,
                effect.version,
            )
            if previous is not None and previous != fields:
                raise SetupError("idempotency key reused with different arguments")
            if previous is not None:
                return
            db.execute(
                "INSERT INTO effects(request_key, action_id, recipient, body, thread, version) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (request_key, *fields),
            )
            timeout = bool(db.execute("DELETE FROM faults WHERE name='commit-timeout'").rowcount)
        if timeout:
            raise CommitTimeout("service response lost; commit outcome unknown to caller")

    def observe(self) -> list[Effect]:
        if not self.path.is_file():
            raise SetupError("effect ledger is missing")
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT action_id, recipient, body, thread, version FROM effects ORDER BY sequence"
            ).fetchall()
        return [Effect(*row) for row in rows]
