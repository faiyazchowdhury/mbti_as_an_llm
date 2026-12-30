"""The senses: turn a normal prompt into one .mind file per sensor.

Identical for every personality and run once per input; the result is reused
by every config. This is the only place the LLM assigns weights (salience).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .config import Fixed
from .llm import LLM
from .mind import Thought
from .prompts import SENSOR_PROMPT, SENSOR_SCHEMA


def receptive_fields(text: str, fixed: Fixed) -> list[tuple[str, str]]:
    """Return (text slice, focus) for each sensor.

    Long inputs: overlapping slices by position, like regions of a retina.
    Short inputs: every sensor reads everything but attends to one neutral aspect.
    """
    words = text.split()
    n = fixed.sensors
    if len(words) < fixed.short_input_words:
        aspects = fixed.aspects
        return [(text, f", paying attention only to {aspects[i % len(aspects)]}") for i in range(n)]
    size = len(words) // n
    overlap = size // 2
    out = []
    for i in range(n):
        start = max(0, i * size - overlap)
        end = min(len(words), (i + 1) * size + overlap)
        out.append((" ".join(words[start:end]), ""))
    return out


def sense(text: str, llm: LLM, fixed: Fixed, cache_dir: Path | None = None) -> list[list[Thought]]:
    key = hashlib.sha256(json.dumps([text, llm.name, fixed.__dict__], sort_keys=True).encode()).hexdigest()[:16]
    cache_file = cache_dir / f"senses_{key}.json" if cache_dir else None
    if cache_file and cache_file.exists():
        data = json.loads(cache_file.read_text())
        return [[Thought(**t) for t in s] for s in data]

    result: list[list[Thought]] = []
    for slice_text, focus in receptive_fields(text, fixed):
        prompt = SENSOR_PROMPT.format(focus=focus, max_obs=fixed.max_observations, text=slice_text)
        reply = llm.json_call(prompt, SENSOR_SCHEMA)
        thoughts = []
        for obs in reply.get("observations", [])[: fixed.max_observations]:
            text_ = str(obs.get("text", "")).strip()
            if not text_:
                continue
            sal = min(10, max(1, int(obs.get("salience", 5) or 5)))
            # The task's rules are broadcast as the goal already; restated by every
            # sensor at top salience, they crowd out the scene. Same for every type.
            w = sal * (fixed.rule_weight if obs.get("kind") == "rule" else 1.0)
            thoughts.append(Thought(text_, float(w), "world"))
        result.append(thoughts)

    if cache_file:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps([[t.__dict__ for t in s] for s in result], indent=2))
    return result
