from typing import List, Dict


class ContextManager:
    """Maintains a rolling window of the last few user and bot turns.

    Used to build a short context string to disambiguate queries.
    """

    def __init__(self, max_turns: int = 5):
        self.max_turns = max_turns
        self.turns: List[Dict[str, str]] = []  # {role: 'user'|'assistant', 'content': str}

    def reset(self) -> None:
        self.turns = []

    def add_user_turn(self, content: str) -> None:
        self._add_turn("user", content)

    def add_bot_turn(self, content: str) -> None:
        self._add_turn("assistant", content)

    def _add_turn(self, role: str, content: str) -> None:
        self.turns.append({"role": role, "content": content})
        if len(self.turns) > self.max_turns * 2:
            self.turns = self.turns[-self.max_turns * 2 :]

    def build_context_text(self) -> str:
        # Only include the last few USER turns to avoid bias from prior answers
        user_turns = [t for t in self.turns if t["role"] == "user"]
        if not user_turns:
            return ""
        recent_users = user_turns[-min(self.max_turns, 2) :]
        lines = [f"User: {t['content']}" for t in recent_users]
        return "\n".join(lines)
