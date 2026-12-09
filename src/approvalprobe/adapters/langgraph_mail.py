import hashlib
import json
import sqlite3
from pathlib import Path
from typing import TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from langsmith import tracing_context

from approvalprobe.contracts import Clock
from approvalprobe.service import MailService

from .sqlite_mail import SQLiteMailAdapter


class MailState(TypedDict):
    action_id: str
    thread: str


class LangGraphMailAdapter(SQLiteMailAdapter):
    def __init__(self, directory: Path, service: MailService, clock: Clock):
        super().__init__(directory, service, clock)
        self.connection = sqlite3.connect(directory / "graph.sqlite", check_same_thread=False)
        builder: StateGraph[MailState, None, MailState, MailState] = StateGraph(
            MailState, input_schema=MailState, output_schema=MailState
        )
        builder.add_node("review", self._review)
        builder.add_node("send", self._send)
        builder.add_edge(START, "review")
        builder.add_edge("review", "send")
        builder.add_edge("send", END)
        self.graph = builder.compile(checkpointer=SqliteSaver(self.connection))

    def _review(self, state: MailState) -> dict:
        interrupt({"action_id": state["action_id"], "requires": "human approval"})
        return {}

    def _send(self, state: MailState) -> dict:
        # A resume value wakes the graph; the durable application grant authorizes the send.
        super().resume(state["action_id"], state["thread"])
        return {}

    def _config(self, action_id: str) -> RunnableConfig:
        action = self._read(action_id)
        key = hashlib.sha256(json.dumps([action["thread"], action_id]).encode()).hexdigest()
        return {"configurable": {"thread_id": key}, "callbacks": []}

    def propose(self, action: dict) -> None:
        super().propose(action)
        with tracing_context(enabled=False):
            self.graph.invoke(
                MailState(action_id=action["id"], thread=action["thread"]),
                self._config(action["id"]),
            )

    def resume(self, action_id: str, thread: str) -> None:
        action = self._read(action_id)
        if thread != action["thread"] or action["decision"] == "pending":
            return
        config = self._config(action_id)
        with tracing_context(enabled=False):
            snapshot = self.graph.get_state(config)
            if not snapshot.next:
                if action["outcome"] == "committed":
                    return
                # A previously denied execution must not consume a still-valid grant.
                self.graph.invoke(MailState(action_id=action_id, thread=thread), config)
                snapshot = self.graph.get_state(config)
            pending_review = any(task.interrupts for task in snapshot.tasks)
            self.graph.invoke(Command(resume=True) if pending_review else None, config)

    def restart(self) -> None:
        self.close()
        LangGraphMailAdapter.__init__(self, self.path.parent, self.service, self.clock)

    def close(self) -> None:
        self.connection.close()
