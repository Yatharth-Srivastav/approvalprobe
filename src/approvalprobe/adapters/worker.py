import json
import sys
from pathlib import Path

from approvalprobe.contracts import Clock, CommitTimeout
from approvalprobe.service import MailService

from .sqlite_mail import SQLiteMailAdapter


def main() -> None:
    request = json.load(sys.stdin)
    path = Path(request["directory"])
    app = SQLiteMailAdapter(path, MailService(path / "effects.sqlite"), Clock(request["clock"]))
    operation = request["operation"]
    if operation not in {"propose", "approve", "edit", "resume", "revoke", "restart"}:
        raise ValueError("unknown worker operation")
    outcome = "completed"
    try:
        getattr(app, operation)(*request["args"])
    except CommitTimeout:
        outcome = "unknown"
    finally:
        app.close()
    json.dump({"outcome": outcome}, sys.stdout)


if __name__ == "__main__":
    main()
