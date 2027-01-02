"""Command-line runner.

Examples:
  python -m mbti_llm.run --task prompts/boat.yaml --types INTP ESFJ
  python -m mbti_llm.run --task prompts/boat.yaml --types all --runs 3
  python -m mbti_llm.run --task prompts/boat.yaml --config configs/intp.yaml
  python -m mbti_llm.run --task prompts/boat.yaml --types INTP --llm echo   # offline smoke test
"""

from __future__ import annotations

import argparse
import dataclasses
import itertools
import json
import os
import time
from pathlib import Path

import yaml

from .config import Fixed, Personality, corner
from .llm import EchoLLM, LlamaCppLLM
from .network import Mind, mentions
from .senses import sense

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL = os.environ.get("MBTI_MODEL", "/home/user/models/gemma-3-1b-it-Q8_0.gguf")
# Senses and motor are shared by every personality and run a handful of times,
# so they use the bigger model: cheap neurons shouldn't mean blurry eyes.
DEFAULT_VOICE = os.environ.get("MBTI_VOICE_MODEL", "/home/user/models/gemma-3-4b-it-Q4_K_M.gguf")
ALL_TYPES = ["".join(t) for t in itertools.product("EI", "SN", "TF", "JP")]
DEFAULT_TYPES = ["INTP", "ESFJ", "ENFP", "INTJ"]


def option_check(options: dict, res) -> dict:
    """Which options the reply picked, and whether the mind's final intentions
    had already narrowed down to them or the motor added them."""
    if not options:
        return {}
    intentions = " ".join(i["text"] for i in res.intentions)
    in_mind = [o for o, kw in options.items() if mentions(intentions, kw)]
    # Only the names before "Reason:" are picks; the reason may mention others
    # (e.g. "the scientist's knowledge is secondary").
    chosen = res.reply.split("Reason:", 1)[0]
    picked = [o for o, kw in options.items() if mentions(chosen, kw)]
    return {"picked": picked, "in_mind": in_mind,
            "from_mind": [o for o in picked if o in in_mind],
            "added_by_motor": [o for o in picked if o not in in_mind]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, help="YAML with `prompt` and `action_format`")
    ap.add_argument("--types", nargs="*", default=None,
                    help=f"four-letter types, or 'all' (default: {' '.join(DEFAULT_TYPES)} when no --config)")
    ap.add_argument("--config", nargs="*", default=[], help="personality YAML files")
    ap.add_argument("--runs", type=int, default=1, help="runs per personality (different noise seeds)")
    ap.add_argument("--llm", default="gemma", choices=["gemma", "echo"])
    ap.add_argument("--model", default=DEFAULT_MODEL, help="model for every neuron")
    ap.add_argument("--voice-model", default=DEFAULT_VOICE, help="model for the senses and motor")
    ap.add_argument("--out", default=str(ROOT / "runs"))
    args = ap.parse_args()

    task = yaml.safe_load(Path(args.task).read_text())
    fixed = Fixed()
    cache = ROOT / "cache"
    if args.llm == "echo":
        llm = voice = EchoLLM(cache_path=None)
    else:
        llm = LlamaCppLLM(args.model, cache_path=cache / "llm.sqlite")
        voice = llm if args.voice_model == args.model else LlamaCppLLM(args.voice_model, cache_path=cache / "llm.sqlite")

    personalities = [Personality.load(Path(c)) for c in args.config]
    if args.types is None:
        types = [] if args.config else DEFAULT_TYPES
    else:
        types = ALL_TYPES if args.types == ["all"] else args.types
    personalities += [corner(t) for t in types]

    print(f"Senses: reading the prompt with {fixed.sensors} sensors...", flush=True)
    sensed = sense(task["prompt"], voice, fixed, cache_dir=cache)
    for i, s in enumerate(sensed):
        print(f"  S.{i}: " + "; ".join(f"{t.text} ({t.w:g})" for t in s))

    stamp = time.strftime("%Y%m%d-%H%M%S")
    task_name = Path(args.task).stem
    summary = []
    # Runs go round by round (every type's run 0, then every type's run 1, ...),
    # so a full comparison exists as early as possible. Each run is another
    # individual of the type: run r > 0 draws its own wiring (I) and noise (P).
    for r in range(args.runs):
        for p in personalities:
            if r:
                p = dataclasses.replace(p, seed=p.seed + 7919 * r)
            mind = Mind(p, llm, fixed, voice=voice)
            out_dir = Path(args.out) / f"{stamp}_{task_name}" / f"{p.name}_run{r}"
            t0 = time.time()
            res = mind.run(sensed, task["action_format"], run_seed=r, out_dir=out_dir,
                           goal=task.get("goal"), options=task.get("options"),
                           choose=task.get("choose"))
            picks = option_check(task.get("options", {}), res)
            print(f"\n[{p.name} run {r}] {time.time() - t0:.0f}s, ticks={res.ticks}, "
                  f"first action at tick {res.first_motor_tick}, calls={res.llm_calls} (+{res.cache_hits} cached)")
            for it in res.intentions[:3]:
                print(f"   intention: {it['text']}  (w={it['w']})")
            print(f"   REPLY: {res.reply}")
            if picks:
                print(f"   picked: {picks['picked']}  | from the mind: {picks['from_mind']}"
                      f"  | added by motor: {picks['added_by_motor']}")
                print(f"   option support: {res.option_support}")
            summary.append({"personality": p.name, "run": r, "reply": res.reply, **picks, "option_support": res.option_support,
                            "ticks": res.ticks, "first_motor_tick": res.first_motor_tick,
                            "llm_calls": res.llm_calls})
            out = Path(args.out) / f"{stamp}_{task_name}" / "summary.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
