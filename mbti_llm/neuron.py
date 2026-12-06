"""One neuron: an LLM call plus code that sets every weight.

Each tick a neuron that received input:
1. pools its inbox and its own decayed thoughts from last tick (working memory);
2. asks the LLM (shared prompt, no weights shown) for the next thoughts, each
   citing its inputs;
3. sets weights with the split rule: an input cited by k outputs gives w/k to each;
4. adds P's noise if noise_at == "everywhere";
5. drops thoughts below F's threshold (relative to the strongest) and the fixed floor;
6. keeps the top `capacity`;
7. returns the list, which the network copies to every outgoing connection.
"""

from __future__ import annotations

import math
import random

from .config import Fixed, Personality
from .llm import LLM
from .mind import Thought, merge_same_text
from .prompts import NEURON_PROMPT, NEURON_SCHEMA, numbered


def split_rule(inputs: list[Thought], outputs: list[tuple[str, list[int]]]) -> list[Thought]:
    """Weights from citations. `outputs` holds (text, cited 0-based input indexes).

    Inputs no output cites are passed through unchanged: the LLM is not allowed
    to filter (that's F's job, done in code)."""
    cite_count = [0] * len(inputs)
    cleaned = []
    for text, cites in outputs:
        cites = sorted({c for c in cites if 0 <= c < len(inputs)})
        if not cites or not text.strip():
            continue
        cleaned.append((text.strip(), cites))
        for c in cites:
            cite_count[c] += 1

    result = []
    for text, cites in cleaned:
        w = sum(inputs[c].w / cite_count[c] for c in cites)
        source = "self" if any(inputs[c].source == "self" for c in cites) else "world"
        result.append(Thought(text, w, source))
    for i, t in enumerate(inputs):
        if cite_count[i] == 0:
            result.append(Thought(t.text, t.w, t.source))
    return merge_same_text(result)


def add_noise(thoughts: list[Thought], sigma: float, rng: random.Random) -> list[Thought]:
    """Multiplicative noise, so it stays proportional whatever the weight scale."""
    if sigma <= 0:
        return thoughts
    return [t.scaled(math.exp(sigma * rng.gauss(0.0, 1.0))) for t in thoughts]


def threshold_and_cap(thoughts: list[Thought], rel_threshold: float, floor: float, capacity: int) -> list[Thought]:
    if not thoughts:
        return []
    top = max(t.w for t in thoughts)
    kept = [t for t in thoughts if t.w >= rel_threshold * top and t.w >= floor]
    kept.sort(key=lambda t: t.w, reverse=True)
    return kept[:capacity]


class Neuron:
    def __init__(self, name: str, llm: LLM, personality: Personality, fixed: Fixed, rng: random.Random):
        self.name = name
        self.llm = llm
        self.p = personality
        self.fixed = fixed
        self.rng = rng
        self.memory: list[Thought] = []
        self.inbox: list[Thought] = []

    def fire(self) -> list[Thought]:
        inputs = merge_same_text(self.inbox + self.memory)
        self.inbox = []
        if not inputs:
            return []
        prompt = NEURON_PROMPT.format(inputs=numbered([t.text for t in inputs]))
        reply = self.llm.json_call(prompt, NEURON_SCHEMA)
        raw = []
        for item in reply.get("thoughts", []):
            try:
                cites = [int(c) - 1 for c in item.get("from", [])]
            except (TypeError, ValueError):
                continue
            raw.append((str(item.get("text", "")), cites))
        out = split_rule(inputs, raw)
        if self.p.noise_at == "everywhere":
            out = add_noise(out, self.p.noise, self.rng)
        out = threshold_and_cap(out, self.p.threshold, self.fixed.weight_floor, self.fixed.capacity)
        self.memory = [t for t in out]
        return out

    def decay(self) -> None:
        keep = 1.0 - self.p.decay
        self.memory = [t.scaled(keep) for t in self.memory if t.w * keep >= self.fixed.weight_floor]
