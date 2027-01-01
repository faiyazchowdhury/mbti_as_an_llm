"""One neuron: an LLM call plus code that sets every weight.

Each tick a neuron that received input:
1. habituates: inputs it has received before (or near-identical rewordings) are
   weakened, so loops only stay alive by producing something new;
   then pools its inbox and its own decayed thoughts from last tick (working memory);
2. asks the LLM (shared prompt, no weights shown) for the next thoughts, each
   citing its inputs;
3. sets weights with the split rule: an input cited by k outputs gives w/k to each;
4. P, dopamine: the central novelty detector boosts thoughts unlike anything
   the mind has had before; P, noradrenaline: weight noise if noise_at == "everywhere"
   (noradrenaline also sets the LLM's sampling temperature in step 2);
5. drops thoughts below F's threshold (relative to the strongest) and the fixed floor;
6. keeps the top `capacity`;
7. returns the list; the network splits its weight across the outgoing connections.
"""

from __future__ import annotations

import math
import random
import re

from .config import Fixed, Personality
from .llm import LLM
from .mind import Thought, merge_same_text
from .prompts import neuron_prompt, neuron_schema, numbered


STOPWORDS = frozenset("""
a an the and or but if then so of to in on at by for from with without into onto as is are was were be been
being am do does did has have had it its this that these those there their they them he she his her we our
you your i my me who whom which what when where why how all any some no not can could would should will may
might must shall than too very just also more most such only own same other each both few many much
""".split())


def words(text: str) -> frozenset[str]:
    """Meaning words only, so rewordings with different filler words still match."""
    raw = "".join(c.lower() if c.isalnum() else " " for c in text).split()
    content = frozenset(w for w in raw if w not in STOPWORDS)
    return content or frozenset(raw)


def jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    return len(a & b) / len(a | b) if (a or b) else 1.0


class NoveltyDetector:
    """One per mind, like the hippocampus: compares each new thought with
    everything the mind has had so far. Novelty = 1 - closest word overlap.
    Thoughts produced in the same tick are judged against the same memory,
    so firing order within a tick doesn't matter."""

    def __init__(self):
        self.seen: list[frozenset[str]] = []
        self.pending: list[frozenset[str]] = []

    def novelty(self, text: str) -> float:
        w = words(text)
        if not self.seen or not w:
            return 1.0
        return 1.0 - max(jaccard(w, s) for s in self.seen)

    def boost(self, thoughts: list[Thought], beta: float) -> list[Thought]:
        """Shift weight toward novel thoughts without creating weight: boosted
        weights are rescaled so the list keeps its original total."""
        for t in thoughts:
            self.pending.append(words(t.text))
        if beta <= 0 or not thoughts:
            return thoughts
        boosted = [t.scaled(math.exp(beta * self.novelty(t.text))) for t in thoughts]
        scale = sum(t.w for t in thoughts) / sum(t.w for t in boosted)
        return [t.scaled(scale) for t in boosted]

    def observe(self, thoughts: list[Thought]) -> None:
        self.pending.extend(words(t.text) for t in thoughts)

    def end_tick(self) -> None:
        self.seen.extend(self.pending)
        self.pending = []


class Habituation:
    """Remembers what a cell has received. A thought seen n times before is
    scaled by factor**n. Fixed for every personality."""

    def __init__(self, factor: float, same: float):
        self.factor = factor
        self.same = same
        self.seen: list[frozenset[str]] = []

    def times_seen(self, text: str) -> int:
        w = words(text)
        if not w:
            return 0
        return sum(1 for s in self.seen if len(w & s) / len(w | s) >= self.same)

    def apply(self, thoughts: list[Thought]) -> list[Thought]:
        out = []
        for t in thoughts:
            n = self.times_seen(t.text)
            out.append(t.scaled(self.factor ** n) if n else t)
        for t in thoughts:
            self.seen.append(words(t.text))
        return out

    def reset(self) -> None:
        self.seen = []


def split_rule(inputs: list[Thought], outputs: list[tuple], consumed: set[int] | None = None) -> list[Thought]:
    """Weights from citations. `outputs` holds (text, cited 0-based input indexes[, kind]).

    Each input's weight is split among the outputs that cite it. Then:
    - kind "same" (inputs saying the same thing in other words): shares are
      summed. Agreement adds up, which is what N's fan-in relies on.
    - kind "new" (an inference, leap or summary of different things): the
      average share. A new idea is as strong as its sources, so a broad summary
      citing everything can't hoard all their weight.
    - kind "task" (only repeats what has to be done or decided): the average
      share too. Restating the question, however often, can't gain weight from
      merging, so it can't crowd out actual answers.
    A missing kind counts as "new".

    Inputs no output cites are passed through unchanged: the LLM is not allowed
    to filter (that's F's job, done in code). Indexes in `consumed` were used by
    lines F dropped: they don't pass through either."""
    cite_count = [0] * len(inputs)
    cleaned = []
    for item in outputs:
        text, cites = item[0], item[1]
        kind = item[2] if len(item) > 2 else "new"
        cites = sorted({c for c in cites if 0 <= c < len(inputs)})
        if not cites or not text.strip():
            continue
        cleaned.append((text.strip(), cites, kind))
        for c in cites:
            cite_count[c] += 1

    result = []
    for text, cites, kind in cleaned:
        shares = [inputs[c].w / cite_count[c] for c in cites]
        w = sum(shares) if kind == "same" else sum(shares) / len(shares)
        source = "self" if any(inputs[c].source == "self" for c in cites) else "world"
        result.append(Thought(text, w, source))
    for i, t in enumerate(inputs):
        if cite_count[i] == 0 and i not in (consumed or set()):
            result.append(Thought(t.text, t.w, t.source))
    return merge_same_text(result)


SEGMENT = re.compile(r"(.+?)\s*[\[(]\s*(?:from|inputs?)?\s*:?\s*(\d+(?:\s*(?:,|and|&)\s*\d+)*)\s*[\])]", re.I)


def parse_lines(text: str, n_inputs: int) -> list[tuple[str, list[int]]]:
    """'The dog may chase the cat [1, 2]' -> ('The dog may chase the cat', [0, 1]).
    A small model sometimes runs several thoughts into one line
    ('A [1] B [2]'), so each citation ends a thought. Text with no usable
    citation is skipped: its weight can't be set."""
    out = []
    for line in text.splitlines():
        line = re.sub(r"^\s*(?:[-*\u2022]|\d+[.)])\s*", "", line).strip()
        for m in SEGMENT.finditer(line):
            cites = sorted({int(c) - 1 for c in re.findall(r"\d+", m.group(2)) if 0 < int(c) <= n_inputs})
            body = re.sub(r"^[\s.,;:-]+", "", m.group(1)).strip().rstrip(".:,;-").strip()[:160]
            if cites and body:
                out.append((body, cites))
    return out


def parse_thoughts(reply: dict, n_inputs: int, max_chars: int = 300) -> list[tuple[str, list[int]]]:
    """{"thoughts": [{"text": ..., "from": [1, 2]}]} -> [(text, [0, 1])]. A thought
    with no valid citation is skipped: its weight can't be set."""
    out = []
    for t in reply.get("thoughts", []) or []:
        if not isinstance(t, dict):
            continue
        text = " ".join(str(t.get("text", "")).split())[:max_chars].strip()
        cites = sorted({int(c) - 1 for c in t.get("from", []) or []
                        if isinstance(c, (int, float)) and 0 < int(c) <= n_inputs})
        if text and cites:
            out.append((text, cites))
    return out


def trusted_cites(text: str, cites: list[int], inputs: list[Thought]) -> list[int]:
    """Keep the cited inputs the line actually draws on (shared meaning words).
    If none share a word (a pure leap), keep the model's citations as given."""
    w = words(text)
    kept = [i for i in cites if w & words(inputs[i].text)]
    return kept or cites


def output_kind(text: str, cited: list[Thought], overlap: float) -> str:
    """'same' if its (two or more) inputs say the same thing, and so does the line, by word
    overlap; otherwise 'new'. Restating the task needs no category of its own:
    'new' already averages, so repeating the question can't build weight."""
    if len(cited) < 2:
        return "new"
    ws = [words(t.text) for t in cited]
    # The inputs must say the same thing as each other (not just each share a
    # word with a line that combines them), and the line must say it too.
    agree = all(jaccard(a, b) >= overlap for i, a in enumerate(ws) for b in ws[i + 1:])
    return "same" if agree and all(jaccard(words(text), w) >= overlap for w in ws) else "new"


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
        self.habituation = Habituation(fixed.habituation, fixed.same_thought)
        self.goal: str | None = None  # the task's question, the same for every neuron
        self.stats: list[dict] = []   # per firing: inputs in, thoughts out (watch for over-merging)

    def fire(self, novelty: "NoveltyDetector | None" = None, call_seed: int = 0) -> list[Thought]:
        fresh = self.habituation.apply(self.inbox)
        inputs = merge_same_text(fresh + self.memory)
        inputs = [t for t in inputs if t.w >= self.fixed.weight_floor]
        self.inbox = []
        if not inputs:
            return []
        prompt = neuron_prompt(numbered([t.text for t in inputs]), self.fixed.max_outputs, self.goal)
        temperature = self.fixed.ne_temperature_per_P * self.p.P
        reply = self.llm.json_call(prompt, neuron_schema(self.fixed.max_outputs),
                                   temperature=temperature, seed=call_seed,
                                   max_tokens=self.fixed.neuron_max_tokens)
        raw = parse_thoughts(reply, len(inputs), self.fixed.thought_chars)[: self.fixed.max_outputs]
        # Code, not the LLM, checks the bookkeeping: a cited input counts only if it
        # shares a meaning word with the line (small models cite almost at random),
        # and code decides whether a line merely restates its inputs.
        raw = [(t, trusted_cites(t, c, inputs)) for t, c in raw]
        raw = [(t, c, output_kind(t, [inputs[i] for i in c], self.fixed.merge_overlap)) for t, c in raw]
        keep = len(raw) if self.p.top_lines <= 0 else self.p.top_lines
        # F: care only about the most important lines. The kept lines get their
        # inputs' full attention (weight); inputs only the dropped lines used are
        # consumed, so they don't pass through either.
        used_by_dropped = {i for _, c, _ in raw[keep:] for i in c}
        out = split_rule(inputs, raw[:keep], consumed=used_by_dropped)
        if novelty is not None:
            out = novelty.boost(out, self.fixed.novelty_per_P * self.p.P)
        if self.p.noise_at == "everywhere":
            out = add_noise(out, self.fixed.ne_noise_per_P * self.p.P, self.rng)
        out = threshold_and_cap(out, self.p.threshold, self.fixed.weight_floor, self.p.capacity)
        self.memory = [t for t in out]
        self.stats.append({"in": len(inputs), "llm_out": len(raw), "kept": len(out)})
        return out

    def decay(self) -> None:
        keep = 1.0 - self.p.decay
        self.memory = [t.scaled(keep) for t in self.memory if t.w * keep >= self.fixed.weight_floor]
