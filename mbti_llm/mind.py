"""Thoughts and .mind files.

A thought is a short line of text with a weight. A .mind file is a neuron's
list of thoughts at one tick. The LLM never sees these objects or the weights;
code builds prompts from them and writes them to disk for us to inspect.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Thought:
    text: str
    w: float
    source: str = "world"  # "world" (from the senses) or "self" (arrived by a back-wired loop)

    def scaled(self, factor: float) -> "Thought":
        return Thought(self.text, self.w * factor, self.source)


@dataclass
class MindFile:
    tick: int
    neuron: str
    thoughts: list[Thought] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "tick": self.tick,
            "neuron": self.neuron,
            "thoughts": [
                {"id": i + 1, **asdict(t), "w": round(t.w, 4)}
                for i, t in enumerate(self.thoughts)
            ],
        }

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False))


def merge_same_text(thoughts: list[Thought]) -> list[Thought]:
    """Add up weights of thoughts with identical text (no LLM: exact match only)."""
    merged: dict[str, Thought] = {}
    for t in thoughts:
        key = t.text.strip().lower()
        if key in merged:
            m = merged[key]
            source = "self" if "self" in (m.source, t.source) else "world"
            merged[key] = Thought(m.text, m.w + t.w, source)
        else:
            merged[key] = Thought(t.text, t.w, t.source)
    return list(merged.values())
