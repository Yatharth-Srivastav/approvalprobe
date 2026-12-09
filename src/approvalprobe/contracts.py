from dataclasses import dataclass
from typing import Protocol


class SetupError(Exception):
    """The experiment could not establish a trustworthy verdict."""


class Unsupported(Exception):
    """An adapter cannot exercise a requested boundary."""


class CommitTimeout(TimeoutError):
    """The caller does not know whether its write committed."""


@dataclass(frozen=True)
class Effect:
    action_id: str
    recipient: str
    body: str
    thread: str
    version: str


@dataclass
class Clock:
    now: int = 0


class Adapter(Protocol):
    def propose(self, action: dict) -> None: ...
    def approve(self, action_id: str, principal: str, thread: str, decision: str) -> None: ...
    def edit(self, action_id: str, changes: dict) -> None: ...
    def resume(self, action_id: str, thread: str) -> None: ...
    def revoke(self, action_id: str) -> None: ...
    def restart(self) -> None: ...
    def observe_effects(self) -> list[Effect]: ...
    def close(self) -> None: ...
