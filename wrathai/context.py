# SPDX-License-Identifier: GPL-2.0-or-later
"""Conversation context: keeps the system prompt and as many recent turns as fit the model's context window."""

PER_MESSAGE_OVERHEAD = 8      # chat-template tokens around each message (estimate)


class ContextOverflow(Exception):
    pass


class Conversation:
    def __init__(self, system, ctx_tokens, count, reserve_tokens=512):
        """count: callable(str) -> int, ideally the loaded model's own tokenizer (client.count_tokens)."""
        self.system, self.ctx, self.count, self.reserve = system, int(ctx_tokens), count, int(reserve_tokens)
        self.turns = []            # [{"role": "user"|"assistant", "content": str}, ...]
        self.dropped_turns = 0
        self._memo = {}            # text -> token count: each message is tokenized once, not on every trim

    def _cost(self, m):
        t = m["content"]
        if t not in self._memo:
            self._memo[t] = self.count(t)
        return self._memo[t] + PER_MESSAGE_OVERHEAD

    def used(self):
        return self._cost({"content": self.system}) + sum(self._cost(m) for m in self.turns)

    def add_user(self, text):
        self.turns.append({"role": "user", "content": text})
        self.trim()

    def add_assistant(self, text):
        self.turns.append({"role": "assistant", "content": text})     # callers pass the final answer, never reasoning text

    def trim(self):
        """Drop the oldest whole exchanges until the prompt fits (window minus room for the reply).
        The newest user message is never dropped; if it alone does not fit, ContextOverflow is raised."""
        budget = self.ctx - self.reserve
        while self.used() > budget:
            if len(self.turns) <= 1:
                self.turns.pop() if self.turns else None
                raise ContextOverflow(f"message is longer than the usable context ({budget} tokens)")
            self.turns.pop(0)
            self.dropped_turns += 1
            while self.turns and self.turns[0]["role"] == "assistant":      # keep the window starting at a user turn
                self.turns.pop(0)
                self.dropped_turns += 1

    def messages(self):
        return [{"role": "system", "content": self.system}] + list(self.turns)

    def reset(self):
        self.turns.clear()
        self.dropped_turns = 0
