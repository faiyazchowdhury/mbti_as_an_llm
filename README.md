# MBTI as an LLM

A hypothesis, and a plan to test it: the four MBTI preferences aren't four
separate personality traits. They're four ways of wiring an information-processing
network. Build an AI system with each kind of wiring and the matching
"personality" should emerge from it, without being prompted in.

This is framed as a hypothesis to test, not a settled result.

- Full design notes for building it: [`docs/design.md`](docs/design.md)
- The original conversation the idea came from: [`docs/conversation.md`](docs/conversation.md)

## The core idea

Four traits are **active mechanisms**. Their opposites aren't mechanisms at all.
They're just what a network does when the mechanism is missing. A plain
feed-forward network is ESTJ by default. You have to add structure to get I, N,
F or P.

| Active trait | Mechanism | Brain analogue | ML analogue | The default (its absence) |
|---|---|---|---|---|
| **Introversion** | Recursion: output loops back in as input before acting | Recurrent circuits, default mode network, inner speech, efference copies | Recurrent nets, chain-of-thought, draft → critique → revise loops | **Extraversion**: input goes straight to output |
| **Intuition** | Compression through a bottleneck: keep the pattern, drop the detail | Cortical abstraction | Information bottleneck, autoencoders, dimensionality reduction | **Sensing**: raw detail kept as it is |
| **Feeling** | High threshold, sparsity: small signals are dropped, a few strong ones decide | Oxytocin recruiting inhibitory interneurons, which makes neurons adapt (saturate) faster | Sparse codes, top-k activations, L1, pruning | **Thinking**: low threshold, every small signal counts (dense) |
| **Perceiving** | Exploration: noise on the signals, so sometimes a weaker option wins | High *tonic* noradrenaline from the locus coeruleus (adaptive gain theory) | High sampling temperature, noisy networks, bandit exploration | **Judging**: always take the most likely option |

A fifth dial with no MBTI letter: **dopamine as decay rate**. Dopamine slows how
fast a neuron "saturates", which lets a thought stay active longer (working
memory). So oxytocin sets the **threshold** and dopamine sets the **decay**:
two separate dials.

Examples of what the theory predicts:

- **INTP**: loops, compresses, keeps every small signal, explores. Slow, heavy
  compute, but it can produce deep insight.
- **ESFJ**: one pass, raw input, high threshold, greedy choice. Near-zero
  latency, always ready to respond.

## Three ways to get a behavior (α, α′, γ)

A system can show a behavior Ω in three different ways, and they aren't the
same thing:

| | What it is | Human analogy | AI analogy |
|---|---|---|---|
| **α** (wired) | The structure produces Ω. It can't do otherwise. | A natural extravert | Architecture, inductive bias |
| **α′** (rewired) | Wired as β, trained until it rewired itself into α′, which behaves like α but isn't identical | An introvert who genuinely learned extraversion over years | Fine-tuning, RLHF, weight updates |
| **γ** (masked) | Still thinks as γ, translates to a fake Ω at the very end. It drops the mask when the pressure goes. | An introvert faking extraversion at a party | System prompts, shallow alignment |

Proposed developmental timeline in humans: ages 0–3 set the wiring (α), 4–15
train by feedback (α′), 16+ is masking (γ).

This project cares about **α**: personality that comes from wiring, not from
prompting.

## The build: a mind made of LLM calls

Level 1 (see the design doc for Levels 2 and 3) builds the wiring *around* an
unmodified LLM:

```
prompt → [ SENSES ] → [ MIND: neurons, wiring, dials ] → [ MOTOR ] → reply / action
           fixed           personality lives here          fixed
```

- **Senses** (eyes and ears) turn a normal prompt into `.mind` files and rate
  each thought's salience. Same for every personality, run once per input.
- **Neuron**: one LLM call (a "mind"). Every neuron has exactly the same prompt:
  write the thoughts that follow from your inputs, and cite which inputs each
  came from. The LLM never sees weights and never assigns them.
- **Activation**: a `.mind` file, a list of thoughts, each with a weight. Code
  computes the weights from the citations.
- **Wiring**: the program's control flow, meaning which mind passes which
  thoughts to which.
- **Motor** (mouth and hands) turns the final output into a reply or action.
  Same for every personality.

Minds are arranged in layers, with several minds per layer, in a
perception–action cycle. Perception runs inward to
consciousness, and action runs outward to the world. Introversion is
**random back-wiring**: with probability `p_I`, a mind's connection points back
to a random *earlier* mind instead of the next one. The wiring is drawn once
from a seed, like a connectome.

```
            PERCEPTION (inward)
senses ──► outer₁ ──► outer₂ ──► inner ──► CONSCIOUSNESS
                        ▲          ▲              │
                        │          └─── loop ─────┤
                        └──── loop ──────┐        │
                                         │        ▼
motor  ◄── outer₁ ◄── outer₂ ◄─────── inner ◄─────┘
            ACTION (outward)
```

| Trait | Where it lives in this layout |
|---|---|
| I | `p_I`: the chance a thought gets looped back to an earlier mind at least once on its way through (code turns it into a per-connection share for the network's depth) |
| N | Layers that compress and expand like an hourglass (8 → 4 → 2 → 4 → 8 → 4 → 2 minds) vs. staying wide (8 in every layer). Each mind has a fixed capacity and adds up the weights of thoughts its inputs share, so a narrow network keeps the common pattern and drops the detail. |
| F | Focus on a few ideas: a high weight threshold, and each mind keeps its top 3 lines and holds 3 thoughts (T keeps and holds 10) |
| P | Exploration, two ways: noradrenaline (noise on weights at consciousness, and the neurons' sampling temperature) and dopamine (a central novelty detector that boosts thoughts unlike anything seen before). One P dial drives both for now. |
| (dopamine) | Per-tick decay of thought weights |

The traits are applied by **plain code**, not by asking the LLM to act a part.
That's what makes them wiring (α) rather than a mask (γ).

## Measuring it

Giving the system an MBTI questionnaire would mostly measure the persona it's
playing. Use behavioral tasks where the theory makes specific predictions
instead:

- P systems explore more on multi-armed bandit tasks.
- F systems ignore small contradictory details. T systems catch them.
- I systems fix more of their own errors but answer more slowly.
- N systems generalize and abstract better but lose literal detail. S systems
  recall details better.

If each "type" behaves as predicted, that's evidence for the framework. If it
doesn't, that's evidence against it.

## Running it

```bash
pip install -r requirements.txt
# Gemma 3 1B (GGUF) from Hugging Face, about 1 GB:
mkdir -p /home/user/models
curl -L -o /home/user/models/gemma-3-1b-it-Q8_0.gguf \
  https://huggingface.co/ggml-org/gemma-3-1b-it-GGUF/resolve/main/gemma-3-1b-it-Q8_0.gguf

python -m pytest -q                                                   # offline tests
python -m mbti_llm.run --task prompts/boat.yaml --types INTP --llm echo   # offline smoke test
python -m mbti_llm.run --task prompts/boat.yaml --config configs/esfj.yaml configs/intp.yaml
python -m mbti_llm.run --task prompts/boat.yaml        # default types: INTP ESFJ ENFP INTJ
python -m mbti_llm.run --task prompts/boat.yaml --types all --runs 3
```

Set `MBTI_MODEL` to use a different GGUF file. Each run writes every neuron's
`.mind` file per tick, plus `result.json`, to `runs/`. LLM calls are cached in
`cache/`, so a repeated or shared input costs nothing.

Code map:

| File | What it is |
|---|---|
| `mbti_llm/prompts.py` | The three fixed prompts: neuron (shared by all), sensor, motor |
| `mbti_llm/senses.py` | Prompt → one `.mind` file per sensor (receptive fields, salience) |
| `mbti_llm/neuron.py` | One neuron: LLM call, split rule, noise, threshold, cap |
| `mbti_llm/network.py` | Wiring (layers, random back-wiring), ticks, consciousness, motor |
| `mbti_llm/config.py` | Personality dials, fixed settings, the 16 corner types |
| `configs/` | Example personalities |
| `prompts/` | Tasks: the prompt plus the answer format only the motor sees |
| `results/` | Results of each experiment so far |

## Status

Runs 1–7 used 3 perception layers of Gemma 3 4B (about 10 s per call). From
run 8 the mind is many small neurons: 7 layers of Gemma 3 1B writing plain
lines (about 3 s per call), with code checking the citations the small model
gets wrong. See docs/design.md, "Many small neurons".
