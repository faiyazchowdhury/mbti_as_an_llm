# Design notes

Everything decided so far about how to build the system, plus the questions
that are still open. The README has the theory in short form.

## 1. Three levels of build

| Level | What changes | Kind of personality | Effort |
|---|---|---|---|
| 1. Wrapper | Nothing inside the LLM. Wiring is built around calls to it. | α at the system level, but each call is still an LLM with its own personality underneath | A weekend, any API |
| 2. Runtime intervention | The activations of an open-weights model, edited while it runs | α inside the network for F (and maybe N) | Weeks, small open model (e.g. Gemma 2 2B), free Colab GPU |
| 3. Built from scratch | The architecture of small transformers trained from scratch (bottleneck layer, looped/weight-shared layers, sparse activations) | True α: wiring before learning | Research project, one GPU. Too small to look like "personality", so it measures mechanisms instead |

**Start with Level 1.** Sections 2–7 describe it.

### Level 2 options for F

- Sparse autoencoder (e.g. Google's Gemma Scope SAEs for Gemma): split a layer's
  activity into features, keep the top-k, zero the rest, write it back. Small k = F,
  large k / no filter = T.
- Cruder: a top-k cut or raised threshold directly in the MLP layers.
- Tools: TransformerLens, nnsight.

An SAE's output is close to a `.mind` file already: named concepts with
strengths. That's the bridge between Level 1 and Level 2.

### Model choice

**Gemma** (open weights) for every LLM call. Reasons:
- Google's Gemma Scope sparse autoencoders make the move to Level 2 possible on
  the same model.
- It runs locally (e.g. through Ollama), with no rate limits and full control of
  temperature and seeds.
- Free hosted APIs, such as Gemini AI Studio or Groq, are fine for prototyping,
  but at about 1,000 calls a day they're too limited for experiments.

The code should keep the model behind one swappable setting.

## 2. The pipeline

```
prompt → [ SENSES ] → [ MIND: neurons, wiring, dials ] → [ MOTOR ] → reply / action
           fixed           personality lives here          fixed
```

- **Senses** (eyes and ears) turn a normal prompt into `.mind` files.
- **Mind** is the network of LLM neurons. All four traits and the decay dial
  live here, and only here.
- **Motor** (mouth and hands) turns the final `.mind` output into a normal reply
  or an action the world understands.

Senses and motor are identical for every personality. Otherwise an S mind and an
N mind would literally see different worlds, and we couldn't separate
perception from personality.

## 3. The `.mind` file

Each neuron's current thoughts, each with a weight. Weights make signals between
neurons graded again, like real activations, instead of plain text.

```json
{
  "tick": 12,
  "thoughts": [
    {"id": 1, "text": "I am hungry",         "w": 4, "source": "world"},
    {"id": 2, "text": "It is night",         "w": 6, "source": "world"},
    {"id": 3, "text": "The fridge is empty", "w": 3, "source": "world"}
  ]
}
```

- `source`: `"world"` (came from the senses) or `"self"` (arrived through a
  back-wired loop). Whether the neuron gets to see it is open (section 9).
- `.mind` files are for code and for us, to inspect and debug. **The LLM never
  sees files.** Code reads them, puts the thoughts in the prompt, reads the
  JSON reply and writes the output file.

## 4. The neuron

### Inputs and outputs

- **Inputs:** thoughts from all of the neuron's input connections, pooled into
  one list. That includes its own thoughts from last tick, shrunk by decay,
  which is its working memory.
- **Output:** **one** list of thoughts, sent down every output connection, like
  one spike going down every branch of an axon. Its weight is **split** across
  the connections, so fan-out and loops can't create weight. The number of
  outputs doesn't change what the LLM does.

### The LLM's task: write the next thoughts and cite their sources

One task covers everything:
- **Grouping:** inputs that say the same thing in different words become one thought.
- **Inference and leaps:** inputs combine into a conclusion, an implication, a
  consequence or a new idea. Leaps are welcome. Changing the facts isn't.
- **Pass-through:** one input is kept as is.

Each output is **one idea**. Different people, objects or facts stay separate
thoughts. (In the first run, neurons crushed six separate people into one
run-on sentence, which made S behave like N and left F nothing to filter.)

```json
[
  {"text": "Late, hungry, nothing at home", "from": [1, 2, 3]},
  {"text": "Need to go out for food",       "from": [1, 3]},
  {"text": "Phone almost dead",             "from": [5]}
]
```

The same task does different things depending on position, without a different
prompt. On the perception path, inputs merge, so lists tend to **shrink**. On the
action path, an intention breaks into concrete steps, so lists tend to **grow**.

### Weights are set by code, never by the LLM

The LLM decides *what follows from what*. Code decides *how much it matters*.

**Split rule:** if an input is cited by k outputs, each gets `w / k` from it.
How an output combines its shares depends on its kind, which the LLM labels:

- **"same"**: it only restates inputs that say the same thing. Shares are
  **summed**, so agreement adds up. This is what N's fan-in relies on.
- **"new"**: anything else (a conclusion, combination, leap or summary). It gets
  the **average** share, so a new idea is as strong as its sources.
- **"task"**: it only repeats what has to be done or decided, without deciding
  anything. It also gets the **average**: restating the question, however
  often, can't gain weight by merging. (Run 4: in ENFP, six rewordings of
  "three people need to be saved" summed up and crowded out actual answers.)

Consequences:
- Weight never grows inside a neuron: a neuron can't create more "energy" than
  it received.
- The LLM can't inflate a thought by citing it many times.
- A broad summary can't hoard weight. Before this rule, every output summed its
  shares, so "Multiple people are on a sinking boat" (citing all ten people)
  always outweighed a concrete proposal citing three. Generic summaries won in
  every personality (run 3 in `results/boat.md`).

### One shared prompt for every neuron

Every neuron gets **exactly the same prompt**, like neurons of one type sharing
the same genes. If prompts differed by position or personality, the personality
could come from the prompts (a γ mask) rather than the wiring.

The prompt is designed to:
- frame the neuron as **thoughts, not messages**. "You are an LLM talking to other
  LLMs" would invite role-play: greetings, explanations, politeness;
- tell it **nothing** about MBTI, its dials, its position, or how big the network
  is;
- **hide the weights** (start this way), so it reasons about meaning and leaves
  importance to the code;
- **forbid filtering:** every input must be cited at least once, because dropping
  is F's job, done in code. (Code also passes through any input the LLM didn't cite.)
- **allow leaps:** an earlier draft said "do not add anything that does not follow
  from the inputs". That stopped invention along with hallucination, so loops
  only restated facts. Now only changing the facts is forbidden.

The current prompt, with two worked examples (one combining, one keeping things
separate), is in `mbti_llm/prompts.py`. Its replies are forced into valid JSON by
constrained decoding.

### What one neuron does each tick

1. **Habituate (code):** an input the neuron has received before, or a
   near-identical rewording (≥ 80% word overlap), is scaled by 0.5 for each
   earlier sighting. Fixed for every personality.
2. **Collect:** pool the inbox with its own decayed thoughts from last tick.
3. **Think (LLM):** write output thoughts with citations.
4. **Weigh (code):** apply the split rule.
5. **Noise (code):** only if P's noise is set to "everywhere" (section 6).
6. **Threshold (code):** drop thoughts below θ × the strongest (F) and below a
   fixed floor.
7. **Cap (code):** keep the top `capacity` thoughts.
8. **Send:** split the list's weight across the output connections.

### Habituation

This comes from the very first idea in the conversation: neurons tire of a
constant signal. Without it, loops just re-chewed the same facts: in the first
INTP run, none of its 50 distinct thoughts went beyond the input. With it, a thought that
comes back unchanged fades, so a loop only stays alive by producing something
new. Recursion becomes "rethink until something new appears", not "repeat".

### Consciousness

Consciousness is **not** an LLM call. It collects what reaches it, habituates
like any cell, and applies F's threshold. Then **every tick** while it holds
thoughts, it adds P's noise, acts on the strongest, and removes it. The choice
goes to the whole action path at **full weight**, like one command reaching
every muscle. (In the first run it chose only when new input arrived, so a wide
network that delivers everything at once got only one choice.)

## 5. Senses and motor

### Senses (the perception layer)

A group of sensor cells that turn a normal prompt into `.mind` files, with
`source: "world"`. They're a different cell type from neurons, like
photoreceptors versus cortex. So:

- They have **their own prompt**, the one exception to "same prompt
  everywhere", but it's still identical across personalities.
- Their **width is fixed**: the number of sensors is the same for every config.
  N's narrowing starts after them.
- **Run once per input, then reused.** The senses don't depend on personality,
  so each prompt is converted once and the same `.mind` files go to all 16
  configs. Every type sees *exactly* the same input, and it saves calls.
- **Weights are born here.** Sensors are the only place the LLM assigns
  weights: it rates each thought's salience (e.g. 1–10) with a fixed rubric.
  Without real loudness, F would collapse into a simple agreement count. The
  LLM's own bias in these ratings is still there, but it's identical for every
  personality, because the output is reused.
- **Goal broadcast.** The task's question ("choose which 3 to save") goes to
  every first-layer neuron, identically for every personality. In the first
  run, only sensors whose aspect covered the question passed it on. Exactly
  the neurons that had it reached a decision, and the rest only described the
  scene. In a brain, the current goal is held in working memory and biases
  processing everywhere, not seen by one patch of retina.
  Its weight (10 in total) is **split** across the first layer, like any
  fan-out, not copied to each neuron. (Run 5: at 10 per neuron, 60 in total,
  the question outweighed the senses. In ESFJ's wide layers its copies
  travelled down separate chains and summed to exactly 60 at the motor.)

**Receptive fields** (how the input is split among sensors):

| Approach | How | Upside | Risk |
|---|---|---|---|
| By position | Each sensor reads an overlapping slice of the text, like retina regions | Overlaps make two sensors notice the same thing, which gives N something to agree on | Short prompts give each sensor almost nothing |
| By aspect | Each sensor reads everything but extracts one kind of thing (facts, people, numbers, requests, time and place…) | Works for short prompts | We choose the aspects. A "feelings" aspect could quietly feed F. |

**Default:** by position with overlap, falling back to a fixed set of neutral
aspects for short inputs.

### Motor

The mirror of the senses. It turns the action path's final output into a normal
reply or a task action (e.g. `pull arm 3`). It has its own prompt, is fixed
across personalities, and is the only part that knows the world's action
format. The mind's neurons never need to.

The motor sees the task's answer format, including the list of options, and
may make the final pick when the mind hands it a short list. It sees the
12 strongest accumulated intentions and may name only people, things or
choices that appear in them; if they name too few, it says the rest is
undecided. (Run 4: the motor added the doctor and captain in all four types,
which is Gemma's own default answer, not the mind's.) Saying so in the prompt
was not enough: in run 5, Gemma ignored the rule. For a choice task (the task
file lists `options` and `choose`), the rule is now enforced by constrained
decoding: code finds which options the intentions mention (whole-word match),
and the motor's JSON schema only allows those or "undecided". An option
counts only if the intentions that mention it carry at least 10% of the
intentions' total weight (`motor_min_share`); allowed options are listed
strongest first, and each run records every option's share
(`option_support`). (Run 6: ESFJ's scientist was mentioned once at 4% of the
weight and still picked.) To tell the
personality's choices from the motor's, each run logs which picked options
were already in the mind's final intentions (`from_mind`) and which the motor
added (`added_by_motor`).

## 6. Layout and dials

Neurons sit in two pathways that meet at consciousness, each layer with several
neurons in parallel:

- **Perception (inward):** senses → outer₁ → outer₂ → … → inner → consciousness
- **Action (outward):** consciousness → inner → … → outer₂ → outer₁ → motor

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

(One neuron per layer is drawn here for readability.)

### I: random back-wiring (recursion)

The whole path (outer perception → … → consciousness → … → outer action) is
ordered from earliest to latest. Each connection normally goes to the next
neuron forward. **With probability `p_I`, it instead points to a randomly
chosen earlier neuron.**

- **E (`p_I ≈ 0`):** almost everything flows forward.
- **I (`p_I` high):** many connections loop back. Some land near (a small
  rethink), some land far (a rehearsed action becomes new perceptual input).

Recursion is **not** one LLM talking to itself. One rule covers every kind of
loop:
- **action → perception:** inner speech, rehearsal, an efference copy;
- **perception → earlier perception:** top-down feedback, where what you think
  shapes what you notice (close to Jung's "subjective factor");
- **action → earlier action:** revising a plan before it reaches the world.

This resembles "small-world" rewiring in network science: start from an
orderly chain and rewire some edges at random.

| Choice | Default | Why |
|---|---|---|
| When the randomness happens | **Once, at build time**, from a seed. The wiring stays fixed after that. | It's a connectome, truly α. Different seeds give different individuals of the same type. It keeps I separate from P, which is per-tick randomness. |
| Seed per type | Each four-letter type gets its own seed (a hash of its name) | Otherwise INTP and INTJ get identical wiring and differ only in F and P |
| How many loops | Exactly `round(p_I × eligible connections)`, at least 1 when `p_I > 0`; which connections loop is random | The network is small (6 connections can loop in an N type), so independent coin flips sometimes left an I type with no loops at all |
| Redirect or copy | **Redirect**: a back-wired connection goes back *instead of* forward | A high-I mind is visibly slower to act, as the theory predicts |
| Which earlier neuron | **Biased toward nearby neurons**: short loops common, long loops rare | More brain-like |
| Stopping | Decay and the F threshold make loops fade out. A **hard cap** on ticks per action is a safety limit. | No infinite loops |

The different kinds of loops could later become separate dials (e.g.
top-down "expectation strength" vs. rehearsal). If they behave the same, keep
one dial. If they differ, MBTI's I may be blending two mechanisms.

### N: narrowing of layers (compression)

N is how quickly layers get narrower going inward, like an autoencoder
bottleneck:

```
S:  8 neurons → 8 neurons → 8 neurons → consciousness
N:  8 neurons → 4 neurons → 2 neurons → consciousness
```

Every neuron has the **same fixed capacity** (maximum number of thoughts), so
fewer neurons means fewer thought slots per layer. That forces compression.
(The design had the action path mirror this. To keep CPU runs fast, the action
path is currently one small fixed layer, `Fixed.action_layers = [2]`, the same
for every personality. In the second run, 102 of ESFJ's 126 neuron calls were
on the action path.)

Narrowing creates fan-in: each neuron gets thoughts from several sources. The
LLM merges the ones that mean the same thing, and code adds their weights. A
thought many sources share ("it's late") ends up heavier than one only a single
source noticed ("smell of pizza"). In a narrow (N) network, what reaches
consciousness is what many parts of the input have in common: the pattern,
not the detail. In a wide (S) network, each neuron has a single source, nothing
merges, and raw detail gets through.

N and F stay independent. F asks whether a thought is loud. N, through fan-in
and limited slots, favors thoughts many sources share. A single very loud
thought can pass F but still lose its slot to heavily summed shared thoughts.

### F: threshold (sparsity)

Drop thoughts with `w < θ` before they are passed on. High θ: a few loud
thoughts decide (F, sparse). Low θ: everything counts (T, dense).

### P: exploration, through two chemicals

The brain seems to explore in two ways, on different systems:

| | Random exploration | Directed exploration |
|---|---|---|
| What it does | Sometimes act on something other than the best option | Deliberately favor the unfamiliar |
| Chemical | **Noradrenaline** (locus coeruleus, high tonic level; adaptive gain theory) | **Dopamine** (dopamine neurons respond to novelty; the RL "novelty bonus") |
| In this system | Noise on weights at consciousness, and the sampling temperature of each neuron's LLM | One central **novelty detector** (like the hippocampus) boosts thoughts unlike anything the mind has had before |

MBTI's P may blend the two. For now **one P dial (0 to 1) drives both**, each
with its own constant in `Fixed`:

| Mechanism | Formula | Constant |
|---|---|---|
| Noradrenaline: noise at consciousness | σ = `ne_noise_per_P` × P | 1.0 |
| Noradrenaline: neuron sampling temperature | T = `ne_temperature_per_P` × P | 0.8 |
| Dopamine: novelty bonus | `w × exp(β × novelty)`, β = `novelty_per_P` × P | 2.0 |

Novelty = 1 − the closest word overlap with anything the mind has had so far,
including the senses' observations. A thought that restates the input gets
almost no bonus. A forward leap ("survivors could rebuild a community") gets a
large one. Thoughts produced in the same tick are judged against the same
memory. Later the two mechanisms can get separate dials. If they behave
differently, that's evidence MBTI's P blends two mechanisms.

**Weight noise details:**

- **Multiplicative noise:** `w × exp(σ · ε)`, so noise stays in proportion
  whatever the weight's scale. σ = 0 is J.
- **At consciousness** with Gumbel-distributed ε, "noise then pick the
  strongest" is mathematically the same as sampling in proportion to `w^(1/σ)`.
  That's a softmax with temperature σ.

Where the noise goes is a setting:

| Location | Effect | When to use |
|---|---|---|
| **Consciousness only** (default) | Clean, independent of the other dials, same as temperature | First experiments, to measure P alone |
| **Everywhere** | More brain-like: noradrenaline acts broadly. P then changes *what is noticed*, not just what is done. Noise can lift weak thoughts over F's threshold (stochastic resonance). | Later, to test the interactions as predictions |

Known interactions with noise everywhere:
- **N cancels it:** summing many inputs averages the noise out. Prediction: an
  NP explores less than an SP with the same σ.
- **I amplifies it:** noise builds up on every pass around a loop.
- **Too much noise looks like misperceiving**, not openness. Keep σ small enough
  to reshuffle priorities without corrupting content.

### Decay (the dopamine dial)

Each tick, a neuron's own previous thoughts come back as input with
`w × (1 − d)`. Decay acts on working memory only, not on messages in flight. Slow decay means thoughts stay active longer (working memory)
and loops run longer.

### Summary

| Dial | Where | Value for the active trait | Value for its opposite |
|---|---|---|---|
| I | `p_I`, back-wiring probability, fixed at build time | High | ≈ 0 (E) |
| N | Layer widths going inward | Narrowing, e.g. 8 → 4 → 2 | Constant, e.g. 8 → 8 → 8 (S) |
| F | Threshold θ on each connection | High | Low (T) |
| P | One dial driving noradrenaline (noise, neuron temperature) and dopamine (novelty bonus) | 1 | 0 (J) |
| Decay | Per neuron or global | (no letter) | |
| Fixed | Capacity per neuron, sensor count, all prompts | | |

### Many small neurons (from run 8)

The goal is divide and conquer: many fast, simple neurons rather than a few
slow, deep ones. Dumber neurons are fine. Agreement between them (merged
thoughts add up) is what should win, and P's novelty bonus gives rare ideas a
chance.

| Setting | Before | Now |
|---|---|---|
| Perception layers | 3 | 7 |
| S widths | 6, 6, 6 | 8 in every layer |
| N widths | 6, 3, 1 (a funnel) | 8, 4, 2, 4, 8, 4, 2 (an hourglass) |
| Model | Gemma 3 4B, about 11 s a call | Gemma 3 1B, about 3 s a call |
| Neuron output | JSON with a kind per thought | Plain lines, most important first, each ending in its input numbers, e.g. `The dog may chase the cat [1, 2]`; at most 10 |
| Thoughts held per neuron | 6 | F 3, T 10 |
| Tick cap | 10 | 24 |
| Decay | 20% per tick | 10% per tick |

- **N as an hourglass.** A strict funnel ends in one neuron that has to carry
  everything. Compress, expand, compress is closer to an autoencoder, and to
  the retina squeezing through the optic nerve before the cortex fans it out.
  Compressing finds a principle; expanding applies it back to the details.
- **I is a whole-path chance.** `p_I` is now the chance that a thought gets
  looped back at least once on its way through. Each connection's share is
  `1 - (1 - p_I)^(1/depth)`. At 35% per connection, 7 layers left a thought
  only 5% chance of getting through unlooped (0.65^7), and in the offline test
  INTP and INTJ never acted. I is now 0.73, the old 3-layer network's value
  (1 - 0.65^3), which works out to about 17% per connection at 7 layers.
- **Code does the bookkeeping, not the model.** JSON took half of 1B's time,
  and 1B labelled unrelated thoughts as "same", which added up their weights.
  Now code decides: a cited input counts only if it shares a meaning word with
  the line (if none does, a pure leap keeps its citations), and a line is
  "same" only if its inputs agree with each other and with it by word overlap
  (`merge_overlap` 0.5). Everything else is "new" and averages; restating the
  task needs no category of its own, because "new" already can't build weight.
- **F focuses on a few ideas, T weighs many.** Every neuron gets the same
  prompt and writes up to 10 lines, most important first. An F neuron keeps
  its top 3 lines and holds 3 thoughts; a T neuron keeps all 10 and holds 10.
  The lines an F neuron keeps get their inputs' full weight; inputs that only
  the dropped lines used are consumed, not passed through. The 60% vs 10%
  threshold stays. The order is the small model's own judgement of importance.
  (Run 8 tried keeping only the top line, on top of the threshold. With 7
  layers that collapsed an F mind onto one thought: in run 10 ENFP's whole mind
  was "A world-renowned scientist cannot swim". Run 9 also showed a bug: the
  kept line got only its share, as if the dropped lines still took theirs.)
- **Senses and motor stay on 4B.** They are shared by every type and run only
  a handful of times. In run 8, 1B sensors reduced the prompt to single words
  ("boat", "mother", "child"), losing "smart", "cannot swim" and even "save 3".
- **Expanding copies, it doesn't split.** A neuron's weight is split between
  its routes: forward is one, each loop back is another. Going forward into a
  wider layer copies the thought at full weight to each neuron there, like an
  axon branching. In run 8, halving at every expansion of the hourglass left
  ENFP's thoughts under the floor by the fifth layer, and it never acted.
  Weights now grow by the expansion factor (at most about 30 times the senses'
  weights in the offline test), but they stay bounded, and F's threshold is relative.
- **Senses keep descriptions.** Up to 20 observations per sensor (was 10, too
  few for 10 people plus the situation), each person kept with what the text
  says about them, and no counting. Before, most sensors wrote "a man is
  present" instead of "a very strong and caring man", dropped the author and
  carpenter, and one invented "There are 11 people on the boat". At 14, every
  sensor still dropped the island prompt's "No rescue is coming … island"
  sentence, so the first island run never saw it.
- **Run-on lines.** 1B often writes several thoughts on one line, each with
  its own citation, so every citation ends a thought.

## 7. A personality is a config

```yaml
# INTP-ish
seed: 1             # wiring draw
p_I: 0.4            # I
layers: [8, 4, 2]   # N (neurons per layer)
threshold: 1        # T (low)
P: 1.0              # P (noradrenaline + dopamine novelty)
noise_at: consciousness
decay: 0.05
```

```yaml
# ESFJ-ish
seed: 1
p_I: 0.0            # E
layers: [8, 8, 8]   # S
threshold: 7        # F (high)
P: 0.0              # J
noise_at: consciousness
decay: 0.3
```

The traits are continuous dials, not binary letters. The 16 types are just
corners of the space.

## 8. Evaluation

Avoid personality questionnaires, which measure the persona being played. Use
tasks where the theory makes a prediction:

| Dial | Task | Prediction |
|---|---|---|
| P | Multi-armed bandit | Higher P → more exploration, more regret early, may find the better arm |
| P | Open dilemmas (the boat) | Higher P → more forward leaps, more varied answers across runs |
| F | Inputs with small contradictory details | High θ ignores them; low θ catches them |
| I | Tasks with checkable errors | Higher `p_I` → more self-correction, higher latency. Different seeds of the same type should vary, but less than different types do. |
| N | Detail recall vs. abstraction/generalization | Narrower layers → better abstraction, worse literal recall |
| Decay | Multi-step tasks needing earlier facts | Slow decay → better retention |
| P × N | Bandit with noise everywhere | NP explores less than SP at the same σ |

Also track the cost of each config: latency, number of LLM calls, tokens.

## 9. Open questions

**Decided:**
1. **Hardware.** Gemma 3 4B (Q4 GGUF) through llama.cpp on the cloud session's
   CPU, about 10 s per call. Gemma 3 1B was too weak: it cited the wrong inputs
   and invented connections. Gemma Scope 2 covers Gemma 3, so Level 2 stays
   possible.
2. **First task.** The sinking boat (`prompts/boat.yaml`). The bandit comes
   later, as the clean number-based test for P.

**Can wait:**
3. **Salience vs. confidence.** Should `w` mean how loud a thought is, how sure
   it is, or both? "There might be a tiger" is low confidence but very loud.
   Leaning: keep them separate, and have F act on salience.
4. **Showing `source` to neurons.** Should a neuron know a thought is
   self-generated? Real brains tag this, and when tagging fails, inner speech
   can be heard as an outside voice. Trust in each source could be a dial.
5. **Showing weights to neurons.** Starting hidden. Showing order without
   numbers is a middle option.
6. **Salience rubric** for the sensors, and how much the LLM's own bias shows in it.
7. **How loosely the LLM groups thoughts.** Loose grouping means more
   abstraction. The prompt is fixed across configs, so this is not a hidden N
   dial, but it does set the baseline.
8. **Sensor count and overlap,** and the list of neutral aspects for short
   inputs.
9. **Noise distribution** away from consciousness (Gumbel vs. Gaussian).
10. **Two Feeling models** came up in the conversation: a high threshold, and
    weighting others' states (`V_total = V(self) + α·V(other)`). They predict
    different things. The threshold version was chosen as the main one.

## 10. Caveats carried over from the conversation

The early Gemini answers overstated several things:

- o1-style reasoning is a learned habit (α′), not wired recursion.
- Temperature is a setting at generation time, not an inductive bias. (In this
  design it's applied by our own wiring, which is fine.)
- "L1 / pruned LLMs are more emotional" isn't a real finding. Pruned models do
  lose rare and subtle cases first and can become more biased.
- The Gemini answers said phasic noradrenaline drives exploration. In
  Aston-Jones & Cohen's adaptive gain theory it's the other way round: phasic
  bursts support exploitation, and a high tonic baseline supports exploration.
- Predicting personality from brain wiring works only weakly (Openness best,
  and only modestly).
- Brian Little's Free Trait Theory does say acting against type has a cost.
  The burnout and immune system claims go beyond his work.

Real related work: Machine Mindset (PKU, MBTI fine-tuning with SFT + DPO),
role-played MBTI personas on bandit tasks, personality-guided code generation,
and activation-steering approaches to personality traits.

## Longer thoughts on 4B (from island 3)

| | Before | Now |
|---|---|---|
| Neuron model | Gemma 3 1B | Gemma 3 4B |
| Neuron output | Plain lines, at most 10 | JSON `{"thoughts": [{"text", "from"}]}`, at most 18 |
| A thought | One short sentence (5–10 words) | One or two sentences, up to 40 words, saying why it matters or what it leads to (code cuts at 300 characters) |
| F | Keeps 3 lines, holds 3 | Keeps 5, holds 5 |
| T | Keeps 10, holds 10 | Keeps 18, holds 18 |
| Senses | Report once, at tick 0 | Report for 3 ticks; P0 habituates to the repeats |
| Sensed rules | Full salience | Sensors tag each observation `rule` or `scene`; rules count half |
| Runs | Same individual each run | Run r > 0 draws its own wiring (I) and noise (P) |

- Short thoughts left no room to link a person to a need ("the carpenter can
  build shelter, so we'll last longer"). Code still decides same/new and
  checks citations, so the JSON adds structure, not trust.
- Minds without loops (E) used to finish after one wave, at about tick 9, often
  with only the task's rules in mind. Continued sensing gives them more waves
  without giving them loops.
- J types at P = 0 are deterministic, and E types have no loops to rewire, so
  ESFJ's runs 1 and 2 repeat run 0 (from the cache).
- Cost: a 4B call writing 18 thoughts takes about 2.3 minutes on 4 CPU cores.
