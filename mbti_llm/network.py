"""The mind: neurons wired in a perception–action cycle.

    senses → P0 → P1 → … → Pk-1 → CONSCIOUSNESS → A0 → … → Ak-1 → motor

Perception widths come from `personality.layers` (N narrows them); the action
path mirrors them. Every forward connection is drawn once from the wiring seed
and some are redirected to a random earlier neuron (I): p_I is the chance a
thought gets looped back at least once along its whole path.
Consciousness is plain code: it adds P's noise and acts on the strongest thought.
The action path has a fixed, small width (Fixed.action_layers) to keep runs fast.
"""

from __future__ import annotations

import json
import math
import random
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .config import Fixed, Personality
from .llm import LLM
from .mind import MindFile, Thought, merge_same_text
from .neuron import Habituation, Neuron, NoveltyDetector, threshold_and_cap
from .prompts import MOTOR_CHOICE_PROMPT, MOTOR_PROMPT, MOTOR_SCHEMA, motor_choice_schema


def forward_map(a: int, b: int, i: int) -> list[int]:
    """Neuron i of a layer of width a connects to these neurons of the next layer (width b)."""
    if a >= b:
        return [i * b // a]
    return list(range(i * b // a, (i + 1) * b // a))


@dataclass
class Edge:
    target: str
    back: bool = False   # True if redirected to an earlier neuron (a loop)


@dataclass
class RunResult:
    personality: str
    reply: str
    intentions: list[dict]
    ticks: int
    first_motor_tick: int | None
    llm_calls: int
    cache_hits: int
    llm_seconds: float
    choices: list[dict] = field(default_factory=list)
    merge_stats: dict = field(default_factory=dict)
    wiring: dict = field(default_factory=dict)
    option_support: dict = field(default_factory=dict)  # each option's share of the motor's intention weight


class Mind:
    def __init__(self, personality: Personality, llm: LLM, fixed: Fixed | None = None,
                 voice: LLM | None = None):
        self.p = personality
        self.llm = llm                 # every neuron
        self.voice = voice or llm      # the motor (and, in run.py, the senses): shared by all types
        self.fixed = fixed or Fixed()
        self.wiring_rng = random.Random(personality.seed)
        k = len(personality.layers)
        if k < 1:
            raise ValueError("need at least one perception layer")

        # Layer list in path order. C (consciousness) sits between the two paths.
        a = len(self.fixed.action_layers)
        self.layer_names = [f"P{i}" for i in range(k)] + ["C"] + [f"A{i}" for i in range(a)] + ["M"]
        self.action_widths = list(self.fixed.action_layers)
        widths = list(personality.layers) + [1] + self.action_widths + [1]
        self.widths = dict(zip(self.layer_names, widths))
        self.order = {name: idx for idx, name in enumerate(self.layer_names)}
        self.neuron_layers = [n for n in self.layer_names if n not in ("C", "M")]

        self.neurons: dict[str, Neuron] = {}
        for layer in self.neuron_layers:
            for i in range(self.widths[layer]):
                name = f"{layer}.{i}"
                self.neurons[name] = Neuron(name, llm, personality, self.fixed, random.Random())
        self.edges: dict[str, list[Edge]] = self._wire()

    # ---------------------------------------------------------------- wiring
    def _forward_edges(self) -> dict[str, list[str]]:
        fwd: dict[str, list[str]] = {}
        names = self.layer_names
        for idx, layer in enumerate(names[:-1]):
            nxt = names[idx + 1]
            a, b = self.widths[layer], self.widths[nxt]
            for i in range(a):
                src = "C" if layer == "C" else f"{layer}.{i}"
                if nxt in ("C", "M"):
                    fwd[src] = [nxt]
                elif layer == "C":
                    fwd[src] = [f"{nxt}.{j}" for j in range(b)]
                else:
                    fwd[src] = [f"{nxt}.{j}" for j in forward_map(a, b, i)]
        return fwd

    def _wire(self) -> dict[str, list[Edge]]:
        rng = self.wiring_rng
        forward = self._forward_edges()
        edges = {src: [Edge(t) for t in targets] for src, targets in forward.items()}
        # Connections that could loop back: any edge whose source has an earlier
        # neuron layer to point at (never from C, never to C or M).
        eligible = [(src, i) for src, targets in forward.items() for i in range(len(targets))
                    if src.split(".")[0] != "C"
                    and any(self.order[l] < self.order[src.split(".")[0]] for l in self.neuron_layers)]
        # The network is small, so we draw exactly round(share x eligible) loops
        # (at least one when p_I > 0)
        # and pick which ones at random: luck changes where the loops are, not
        # whether an I type has any.
        # p_I is the chance a thought gets looped back at least once on its way
        # through. With `depth` layers that can loop, each connection's share is
        # 1 - (1 - p_I)^(1/depth), so I means the same at any depth.
        depth = max(1, len(self.neuron_layers) - 1)
        per_edge = 1 - (1 - min(self.p.p_I, 1.0)) ** (1 / depth)
        self.loop_share = per_edge
        k = 0 if self.p.p_I <= 0 else max(1, round(per_edge * len(eligible)))
        rng.shuffle(eligible)
        fwd_left = {}
        for src, targets in forward.items():
            layer = src.split(".")[0]
            fwd_left[layer] = fwd_left.get(layer, 0) + len(targets)
        for src, i in eligible:
            if k == 0:
                break
            layer = src.split(".")[0]
            # Every layer keeps at least one forward connection, so signals can still reach the world.
            if fwd_left[layer] == 1:
                continue
            src_idx = self.order[layer]
            earlier = [l for l in self.neuron_layers if self.order[l] < src_idx]
            # Short loops are more likely than long ones.
            weights = [self.p.loop_bias ** (src_idx - self.order[l] - 1) for l in earlier]
            back_layer = rng.choices(earlier, weights=weights)[0]
            edges[src][i] = Edge(f"{back_layer}.{rng.randrange(self.widths[back_layer])}", back=True)
            fwd_left[layer] -= 1
            k -= 1
        return edges

    def wiring_summary(self) -> dict:
        return {src: [(e.target, "back" if e.back else "fwd") for e in es] for src, es in self.edges.items()}

    # ------------------------------------------------------------------- run
    def run(self, sensor_thoughts: list[list[Thought]], action_format: str,
            run_seed: int = 0, out_dir: Path | None = None, goal: str | None = None,
            options: dict[str, list[str]] | None = None, choose: int | None = None) -> RunResult:
        noise_rng = random.Random(run_seed * 7919 + self.p.seed)
        for n in self.neurons.values():
            n.rng = noise_rng
            n.memory, n.inbox, n.stats = [], [], []
            n.goal = goal
            n.habituation.reset()
        c_habit = Habituation(self.fixed.habituation, self.fixed.same_thought)
        novelty = NoveltyDetector()
        call_seeds = random.Random(run_seed * 104729 + self.p.seed)
        calls0, hits0, secs0 = self.llm.calls, self.llm.cache_hits, self.llm.seconds
        keep = 1.0 - self.p.decay
        floor = self.fixed.weight_floor

        def log(tick: int, name: str, thoughts: list[Thought]):
            if out_dir is not None:
                MindFile(tick, name, thoughts).save(out_dir / f"tick_{tick:02d}" / f"{name}.mind.json")

        # Tick 0: the senses deliver to the first perception layer.
        c_store: list[Thought] = []
        m_store: list[Thought] = []
        n_sensors = len(sensor_thoughts)

        def sense(tick: int):
            for s, thoughts in enumerate(sensor_thoughts):
                log(tick, f"S.{s}", thoughts)
                novelty.observe(thoughts)
                for j in forward_map(n_sensors, self.widths["P0"], s):
                    self.neurons[f"P0.{j}"].inbox.extend(thoughts)

        sense(0)
        # Goal broadcast: every first-layer neuron knows what is being asked.
        # Same for every personality: part of the senses, not of the mind.
        # Like any fan-out, the goal's weight is split, not copied, so the
        # question can't outweigh what the senses deliver.
        if goal:
            share = self.fixed.goal_weight / self.widths["P0"]
            for j in range(self.widths["P0"]):
                self.neurons[f"P0.{j}"].inbox.append(Thought(goal, share, "world"))

        choices: list[dict] = []
        first_motor_tick = None
        tick = 0
        for tick in range(1, self.fixed.max_ticks + 1):
            pending: list[tuple[str, list[Thought], bool]] = []

            for name, neuron in self.neurons.items():
                if not neuron.inbox:
                    continue
                out = neuron.fire(novelty, call_seeds.randrange(2**31))
                log(tick, name, out)
                # The output's weight is split between its routes: going forward
                # is one route, each loop back is another, so loops can't create
                # weight out of nothing. Going forward into a wider layer copies the
                # thought at full weight to each neuron there (divergence, like an
                # axon branching), so an expanding layer doesn't dilute it.
                es = self.edges[name]
                routes = sum(e.back for e in es) + (1 if any(not e.back for e in es) else 0)
                share = 1.0 / routes
                for e in es:
                    pending.append((e.target, [t.scaled(share) for t in out], e.back))

            # Deliver messages for next tick. (Decay acts on working memory only.)
            delivered_any = False
            c_inbox: list[Thought] = []
            for target, thoughts, back in pending:
                moved = [Thought(t.text, t.w, "self" if back else t.source)
                         for t in thoughts if t.w >= floor]
                if not moved:
                    continue
                delivered_any = True
                if target == "C":
                    c_inbox.extend(moved)
                elif target == "M":
                    m_store = merge_same_text(m_store + moved)
                    if first_motor_tick is None:
                        first_motor_tick = tick
                else:
                    self.neurons[target].inbox.extend(moved)

            # Consciousness: code only. It habituates like any cell, applies F's
            # threshold, then each tick acts on its strongest thought (after P's noise).
            if c_inbox:
                c_store = merge_same_text(c_store + c_habit.apply(c_inbox))
            c_store = threshold_and_cap(c_store, self.p.threshold, floor, self.p.capacity)
            if c_store:
                log(tick, "C", c_store)
                choice = self._choose(c_store, noise_rng)
                choices.append({"tick": tick, "thought": choice.text, "w": round(choice.w, 3),
                                "candidates": len(c_store)})
                c_store = [t for t in c_store if t.text != choice.text]
                # The decision goes out at full weight to the whole action path,
                # like one command reaching every muscle.
                for e in self.edges["C"]:
                    self.neurons[e.target].inbox.append(Thought(choice.text, choice.w, choice.source))
                delivered_any = True

            novelty.end_tick()
            # Working memory decays everywhere.
            for n in self.neurons.values():
                n.decay()
            c_store = [t.scaled(keep) for t in c_store if t.w * keep >= floor]
            if m_store:
                log(tick, "M", m_store)
            # The world stays in view: the senses keep reporting for a few ticks.
            # Each P0 neuron habituates to the repeats, so they fade, but they
            # start new waves of thought, also in a mind without loops (E).
            if tick < self.fixed.sense_ticks:
                sense(tick)
                delivered_any = True

            if not delivered_any and not c_store and not any(n.inbox for n in self.neurons.values()):
                break

        reply, intentions = self._motor(m_store, action_format, options, choose)
        result = RunResult(
            personality=self.p.name, reply=reply, intentions=intentions, ticks=tick,
            first_motor_tick=first_motor_tick,
            llm_calls=self.llm.calls - calls0, cache_hits=self.llm.cache_hits - hits0,
            llm_seconds=round(self.llm.seconds - secs0, 1), choices=choices,
            merge_stats=self._merge_stats(), wiring=self.wiring_summary(),
            option_support=self.last_support,
        )
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "personality.json").write_text(json.dumps(asdict(self.p), indent=2))
            (out_dir / "result.json").write_text(json.dumps(asdict(result), indent=2, ensure_ascii=False))
        return result

    def _merge_stats(self) -> dict:
        """Inputs in vs. thoughts the LLM wrote, per layer. In a wide (S) network
        these should stay close; a big drop means the LLM itself is compressing."""
        per_layer: dict[str, dict] = {}
        for n in self.neurons.values():
            layer = n.name.split(".")[0]
            agg = per_layer.setdefault(layer, {"firings": 0, "in": 0, "llm_out": 0})
            for s in n.stats:
                agg["firings"] += 1
                agg["in"] += s["in"]
                agg["llm_out"] += s["llm_out"]
        return per_layer

    def _choose(self, thoughts: list[Thought], rng: random.Random) -> Thought:
        """Act on the strongest thought after noise. With Gumbel noise this equals
        sampling in proportion to w^(1/sigma), i.e. a softmax with temperature sigma."""
        sigma = self.fixed.ne_noise_per_P * self.p.P
        def score(t: Thought) -> float:
            g = -math.log(-math.log(max(rng.random(), 1e-12))) if sigma > 0 else 0.0
            return math.log(t.w) + sigma * g
        return max(thoughts, key=score)

    def _motor(self, m_store: list[Thought], action_format: str,
               options: dict[str, list[str]] | None = None, choose: int | None = None) -> tuple[str, list[dict]]:
        self.last_support = {}
        if not m_store:
            return "(no action reached the world)", []
        top = sorted(m_store, key=lambda t: t.w, reverse=True)[: self.fixed.motor_intentions]
        intentions = [{"text": t.text, "w": round(t.w, 3)} for t in top]
        listed = "\n".join(f"{i+1}. {t.text}" for i, t in enumerate(top))
        if not (options and choose):
            prompt = MOTOR_PROMPT.format(action_format=action_format, intentions=listed)
            return self.voice.json_call(prompt, MOTOR_SCHEMA).get("reply", ""), intentions
        # A choice task: the motor may only name options that carry a real share
        # of the mind's intention weight, strongest first. A name mentioned once,
        # weakly, is noise, not a decision.
        total = sum(t.w for t in top)
        support = {o: sum(t.w for t in top if mentions(t.text, kw)) for o, kw in options.items()}
        allowed = sorted((o for o in options if support[o] >= self.fixed.motor_min_share * total),
                         key=lambda o: -support[o])
        self.last_support = {o: round(w / total, 3) for o, w in support.items() if w > 0}
        prompt = MOTOR_CHOICE_PROMPT.format(action_format=action_format, intentions=listed,
                                            allowed=", ".join(allowed) if allowed else "nothing")
        out = self.voice.json_call(prompt, motor_choice_schema(allowed, choose))
        picked = []
        for c in out.get("choices", []):
            if c in allowed and c not in picked:
                picked.append(c)
        names = picked + ["undecided"] * (choose - len(picked))
        reply = f"Save: {', '.join(names)}. Reason: {out.get('reason', '').strip()}"
        return reply, intentions


def mentions(text: str, keywords: list[str]) -> bool:
    """Whole-word match, allowing plurals and possessives ("child" matches
    "children" and "child's", "man" doesn't match "many")."""
    return any(re.search(rf"\b{re.escape(k)}(s|es|ren|'s|’s)?\b", text, re.IGNORECASE) for k in keywords)
