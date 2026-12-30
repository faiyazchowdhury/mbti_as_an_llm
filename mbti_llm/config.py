"""Personality configs and the fixed settings shared by every personality."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path
import zlib

import yaml


@dataclass
class Fixed:
    """Identical for every personality. Changing these changes the 'species', not the type."""

    sensors: int = 6               # number of sense cells
    max_outputs: int = 18          # max thoughts a neuron's LLM writes per firing, most important first (same prompt for all)
    merge_overlap: float = 0.5     # word overlap at which code counts an output as a restatement of its inputs
    neuron_max_tokens: int = 1400  # room for up to 18 thoughts of one or two sentences, as JSON
    thought_chars: int = 300       # code cuts a thought longer than this (about 50 words)
    motor_intentions: int = 12     # strongest accumulated intentions the motor sees
    motor_min_share: float = 0.1   # an option the motor may name needs this share of the intentions' weight
    goal_weight: float = 10.0      # total weight of the goal broadcast, split across the first layer
    weight_floor: float = 0.5      # absolute minimum weight; lets loops fade out
    sense_ticks: int = 3           # the senses keep reporting for this many ticks (habituation fades repeats)
    rule_weight: float = 0.5       # sensed rules (what must be decided, limits) count this much of their salience
    max_ticks: int = 24            # safety cap on ticks per run (enough to cross 7 layers and loop)
    habituation: float = 0.5       # weight factor each time a neuron receives a thought it has seen before
    same_thought: float = 0.8      # word overlap (Jaccard) at which two thoughts count as the same for habituation
    # P drives two mechanisms, each with its own constant (both equal to P for now):
    ne_noise_per_P: float = 1.0        # noradrenaline: noise sigma at consciousness (and everywhere, if set)
    ne_temperature_per_P: float = 0.8  # noradrenaline: sampling temperature of each neuron's LLM
    novelty_per_P: float = 2.0         # dopamine: novelty bonus beta, w * exp(beta * novelty)
    action_layers: list[int] = field(default_factory=lambda: [2])  # action path (kept small for speed)
    short_input_words: int = 200   # below this, sensors split by aspect instead of position
    max_observations: int = 20     # per sensor (room for 10 people, the situation and what comes after)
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
    seed: int = 1                       # draws the wiring (I); runs draw P's randomness separately
    p_I: float = 0.0                    # I: chance a thought is looped back at least once on its way through
                                        #    (code turns it into a per-connection share from the depth)
    layers: list[int] = field(default_factory=lambda: [8] * 7)  # N: perception widths, inward
    threshold: float = 0.1              # F: drop thoughts below threshold x strongest in the list
    top_lines: int = 0                  # F: keep only a neuron's top N lines (0 = all it writes)
    capacity: int = 10                  # F: max thoughts a neuron (and consciousness) holds
    P: float = 0.0                      # P: exploration, 0 (J) to 1 (P); drives noradrenaline and dopamine novelty
    noise_at: str = "consciousness"     # where noradrenaline's weight noise acts: "consciousness" or "everywhere"
    decay: float = 0.1                  # working memory: fraction of weight lost per tick
    loop_bias: float = 0.5              # I: chance ratio of each extra layer of loop distance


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
    # 0.73 = the old 3-layer network's chance of a loop along a path (1 - 0.65^3).
    "I": [("p_I", 0.0, 0.73)],
    "N": [("layers", [8] * 7, [8, 4, 2, 4, 8, 4, 2])],   # an hourglass: compress, expand, compress
    # F focuses on a few ideas, T weighs many: lines kept and thoughts held.
    "F": [("threshold", 0.1, 0.6), ("top_lines", 18, 5), ("capacity", 18, 5)],
    "P": [("P", 0.0, 1.0)],
}


def type_seed(mbti: str) -> int:
    """Each type gets its own wiring draw, so types that share I (e.g. INTP and
    INTJ) don't end up with identical loops. Stable across runs and machines."""
    return zlib.crc32(mbti.upper().encode()) % 10_000 + 1


def corner(mbti: str, seed: int | None = None, **overrides) -> Personality:
    """Build a corner-of-the-space personality from a four-letter type, e.g. 'INTP'."""
    mbti = mbti.upper()
    if seed is None:
        seed = type_seed(mbti)
    assert len(mbti) == 4 and mbti[0] in "IE" and mbti[1] in "NS" and mbti[2] in "FT" and mbti[3] in "PJ", mbti
    values = {}
    for letter, settings in DIALS.items():
        for attr, off, on in settings:
            values[attr] = on if letter in mbti else off
    return Personality(name=mbti, seed=seed, **values, **overrides)
