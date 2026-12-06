"""Personality configs and the fixed settings shared by every personality."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml


@dataclass
class Fixed:
    """Identical for every personality. Changing these changes the 'species', not the type."""

    sensors: int = 6               # number of sense cells
    capacity: int = 6              # max thoughts a neuron holds
    weight_floor: float = 0.5      # absolute minimum weight; lets loops fade out
    max_ticks: int = 10            # safety cap on ticks per run
    habituation: float = 0.5       # weight factor each time a neuron receives a thought it has seen before
    same_thought: float = 0.8      # word overlap (Jaccard) at which two thoughts count as the same for habituation
    short_input_words: int = 200   # below this, sensors split by aspect instead of position
    max_observations: int = 10     # per sensor
    aspects: list[str] = field(default_factory=lambda: [
        "the people or things involved",
        "what is happening",
        "what is being asked or required",
        "limits and constraints",
        "details about each person or thing",
        "anything unusual or surprising",
    ])


@dataclass
class Personality:
    name: str = "unnamed"
    seed: int = 1                       # draws the wiring (I) and the noise stream (P)
    p_I: float = 0.0                    # I: probability a connection points back to an earlier neuron
    layers: list[int] = field(default_factory=lambda: [6, 6, 6])  # N: perception widths, inward
    threshold: float = 0.1              # F: drop thoughts below threshold x strongest in the list
    noise: float = 0.0                  # P: noise scale sigma
    noise_at: str = "consciousness"     # P: "consciousness" or "everywhere"
    decay: float = 0.2                  # dopamine: fraction of weight lost per tick
    loop_bias: float = 0.5              # I: chance ratio of each extra layer of loop distance

    @property
    def action_layers(self) -> list[int]:
        return list(reversed(self.layers))

    @classmethod
    def load(cls, path: Path) -> "Personality":
        data = yaml.safe_load(Path(path).read_text()) or {}
        known = {f.name for f in fields(cls)}
        unknown = set(data) - known
        if unknown:
            raise ValueError(f"unknown config keys: {sorted(unknown)}")
        return cls(**data)


# The two ends of each dial, used to build the 16 corner types.
DIALS = {
    "I": ("p_I", 0.0, 0.35),
    "N": ("layers", [6, 6, 6], [6, 3, 1]),
    "F": ("threshold", 0.1, 0.6),
    "P": ("noise", 0.0, 1.0),
}


def corner(mbti: str, seed: int = 1, **overrides) -> Personality:
    """Build a corner-of-the-space personality from a four-letter type, e.g. 'INTP'."""
    mbti = mbti.upper()
    assert len(mbti) == 4 and mbti[0] in "IE" and mbti[1] in "NS" and mbti[2] in "FT" and mbti[3] in "PJ", mbti
    values = {}
    for letter, (attr, off, on) in DIALS.items():
        values[attr] = on if letter in mbti else off
    return Personality(name=mbti, seed=seed, **values, **overrides)
