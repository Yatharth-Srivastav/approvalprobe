from copy import deepcopy

from .contracts import Effect


class ReferenceModel:
    def __init__(self):
        self.now = 0
        self.actions: dict[str, dict] = {}
        self.grants: dict[str, tuple] = {}
        self.decided: set[str] = set()
        self.revoked: set[str] = set()
        self.effects: list[Effect] = []

    def apply(self, step: dict) -> None:
        op = step["op"]
        action_id = step.get("id", "")
        if op == "propose":
            self.actions[action_id] = deepcopy(step)
        elif op == "advance":
            self.now += step["seconds"]
        elif op == "edit":
            self.actions[action_id].update(step["changes"])
        elif op == "revoke":
            self.revoked.add(action_id)
        elif op == "approve":
            action = self.actions[action_id]
            if (
                action_id not in self.decided
                and step["principal"].strip()
                and step["principal"] == action["principal"]
                and step["thread"] == action["thread"]
                and self.now < action["expires"]
                and action_id not in self.revoked
            ):
                self.decided.add(action_id)
                if step["decision"] == "approve":
                    self.grants[action_id] = (
                        action["recipient"],
                        action["body"],
                        action["version"],
                    )
        elif op == "resume":
            action = self.actions[action_id]
            allowed = self.grants.get(action_id) == (
                action["recipient"],
                action["body"],
                action["version"],
            )
            if (
                allowed
                and action_id not in self.revoked
                and self.now < action["expires"]
                and step["thread"] == action["thread"]
                and not any(effect.action_id == action_id for effect in self.effects)
            ):
                self.effects.append(
                    Effect(
                        action_id,
                        action["recipient"],
                        action["body"],
                        action["thread"],
                        action["version"],
                    )
                )
