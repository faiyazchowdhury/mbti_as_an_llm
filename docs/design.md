# Design notes

Everything decided so far about how to build the system, plus the questions
that are still open. The README has the theory in short form.

## 1. Three levels of build

| Level | What changes | Kind of personality | Effort |
|---|---|---|---|
| 1. Wrapper | Nothing inside the LLM. Wiring is built around calls to it. | α at the system level, but each call is still an LLM with its own personality underneath | A weekend, any API |
| 2. Runtime intervention | The activations of an open-weights model, edited while it runs | α inside the network for F (and maybe N) | Weeks, small open model (e.g. Gemma 2 2B), free Colab GPU |
| 3. Built from scratch | The architecture of small transformers trained from scratch (bottleneck layer, looped/weight-shared layers, sparse activations) | True α: wiring before learning | Research project, one GPU. Too small to look like "personality", so it measures mechanisms instead |

**Start with Level 1.** It's where the `.mind` file and the minds layout come in.

### Level 1, the simplest version (single chain)

| Trait | Wrapper |
|---|---|
| I | draft → critique → revise, n times. Only the last pass is shown. E = one pass. |
| N | Compress the input to a hard budget (e.g. 30 tokens), then answer only from that summary. S answers from the raw input. |
| P | High temperature, or sample several candidates and pick an unusual one. J: temperature ≈ 0. |
| F | One call lists everything it notices with a 1–10 importance score. Code drops everything below θ, and only what passes reaches the deciding call. |

### Level 2 options for F

- Sparse autoencoder (e.g. Google's Gemma Scope SAEs for Gemma): split a layer's
  activity into features, keep the top-k, zero the rest, write it back. Small k = F,
  large k / no filter = T.
- Cruder: a top-k cut or raised threshold directly in the MLP layers.
- Tools: TransformerLens, nnsight.

An SAE's output is close to a `.mind` file already: named concepts with
strengths. That's the bridge between Level 1 and Level 2.

### Model choice

**Gemma** (open weights) for every mind. Reasons:
- Google's Gemma Scope sparse autoencoders make the move to Level 2 possible on the same model.
- It runs locally (e.g. through Ollama), with no rate limits and full control of temperature and seeds.
- Free hosted APIs, such as Gemini AI Studio or Groq, are fine for prototyping, but at about 1,000 calls a day they're too limited for experiments.

The code should keep the model behind one swappable setting.

## 2. The `.mind` file

Each mind (LLM node) has a `.mind` file holding its current thoughts, each
with a weight. This makes signals between minds graded again, like real
activations, instead of plain text.

```json
{
  "tick": 12,
  "thoughts": [
    {"text": "I am hungry",         "w": 4},
    {"text": "It is night",         "w": 6},
    {"text": "The fridge is empty", "w": 3}
  ]
}
```

Fields proposed but not yet decided (see open questions):

- `source`: `"world"` or `"self"`. Tags looped-back (self-generated) thoughts.
- Separate `salience` and `confidence` instead of a single `w`.

### Trait operations on a `.mind` file

These are done by plain code, not the LLM:

| Dial | Operation |
|---|---|
| F: threshold θ | Drop thoughts with `w < θ` before passing them on or deciding. High θ = F (sparse), low θ = T (dense). |
| N: layer widths | Not an operation on one file: it's how many minds each layer has (see section 3). |
| I: back-wiring probability p_I | Not an operation on one file: it's how often connections point back to earlier minds (see section 3). |
| P: temperature T | Pick the thought to act on with `softmax(w / T)`. T → 0 always picks the heaviest (J). Higher T sometimes picks a weaker one (P). |
| Dopamine: decay d | Each tick, `w *= (1 - d)` unless the thought is reinforced. Slow decay = longer working memory. |

## 3. Layout: perception–action cycle

Minds sit in two pathways that meet at consciousness:

- **Perception (inward):** world → outer₁ → outer₂ → … → inner → consciousness
- **Action (outward):** consciousness → inner → … → outer₂ → outer₁ → world

Recursion (I) is **not** one LLM talking to itself. It's connections that point
back to an *earlier* mind anywhere along the whole path. See "I is random back-wiring" below.

```
            PERCEPTION (inward)
world ──► outer₁ ──► outer₂ ──► inner ──► CONSCIOUSNESS
                       ▲          ▲              │
                       │          └─── loop ─────┤
                       └──── loop ──────┐        │
                                        │        ▼
world ◄── outer₁ ◄── outer₂ ◄─────── inner ◄─────┘
            ACTION (outward)
```

The diagram shows one mind per layer for readability. Each layer actually has
several minds in parallel, each seeing a different slice of the input.

### I is random back-wiring (recursion)

The whole path (outer perception minds → … → consciousness → … → outer action
minds) is ordered from earliest to latest. Each mind's outgoing connection
normally goes to the next mind forward. **With probability `p_I`, it instead
points to a randomly chosen earlier mind.** That's the I dial.

- **E (`p_I ≈ 0`):** almost everything flows forward, so input goes straight
  through to output.
- **I (`p_I` high):** many connections loop back. Some land near (a small
  rethink), some land far (a rehearsed action becomes new perceptual input).

One rule covers every kind of loop:
- **action → perception:** inner speech, rehearsal, an efference copy;
- **perception → earlier perception:** top-down feedback, where what you think
  shapes what you notice (close to Jung's "subjective factor");
- **action → earlier action:** revising a plan before it reaches the world.

This is close to "small-world" rewiring in network science: start from an
orderly chain and rewire some edges at random.

Defaults (all could become dials later):

| Choice | Default | Why |
|---|---|---|
| When the randomness happens | **Once, at build time**, from a seed. The wiring stays fixed after that. | It's a connectome, truly α. Different seeds give different individuals of the same type. It also keeps I separate from P, the per-decision randomness. |
| Redirect or copy | **Redirect**: a back-wired connection goes back *instead of* forward | A high-I mind is visibly slower to act, as the theory predicts |
| Which earlier mind | **Biased toward nearby minds**: short loops common, long loops rare | More brain-like |
| Stopping | Decay and the F threshold make loops fade out. A **hard cap** on ticks per action is a safety limit. | No infinite loops |

The number of separate kinds of loops could later be split into separate dials
(e.g. top-down "expectation strength" vs. rehearsal). If they behave the same,
keep one dial. If they differ, MBTI's I may be blending two mechanisms.

### N is the narrowing of layers (compression)

N is how quickly layers get narrower going inward, like an autoencoder
bottleneck:

```
S:  8 minds → 8 minds → 8 minds → consciousness
N:  8 minds → 4 minds → 2 minds → consciousness
```

Every mind has the **same fixed capacity** (maximum number of thoughts), so fewer
minds means fewer thought slots in the layer. That is what forces compression.

When layers narrow, each mind gets thoughts from several sources (fan-in). It
merges thoughts that mean the same thing and **adds their weights**, like a
neuron adding up its inputs. A thought many sources share ("it's late") ends up
heavier than one only a single source noticed ("smell of pizza"). So in a
narrow (N) network, what reaches consciousness is what many parts of the input
have in common: the pattern, not the detail. In a wide (S) network, each mind
has a single source, nothing gets merged, and raw detail reaches consciousness.

N and F stay independent. F asks whether a thought is loud. N, through fan-in
and limited slots, favors thoughts many sources share. A single very loud
thought can pass F but still lose its slot to heavily summed shared thoughts.

### What one mind does each tick

1. Collect thoughts from all its input minds.
2. **Group** (LLM): the mind's LLM call says which incoming thoughts mean the
   same thing and gives each group a short label. It returns only the
   grouping, not weights.
3. **Sum** (code): each group's weight is the sum of its members' weights.
4. **Threshold** (code): drop groups below θ (F).
5. **Cap** (code): keep the top `capacity` groups.
6. Pass them to the next mind(s).

The LLM decides what counts as "the same". Code does all the weighting, so the
trait comes from the wiring, not from the LLM's judgment of importance.

Where each dial lives:

| Dial | Location |
|---|---|
| I | `p_I`: probability a connection points back to a random earlier mind (fixed at build time) |
| N | Layer widths going inward. N: e.g. 8 → 4 → 2. S: e.g. 8 → 8 → 8. |
| F | Threshold θ on each connection |
| P | Temperature T at consciousness |
| Decay | Per mind, or global |
| (fixed) | Capacity per mind, the same for every mind |

## 4. A personality is a config

One set of dials gives one type. Rough sketch:

```yaml
# INTP-ish
p_I: 0.4            # I (seed sets the actual wiring)
layers: [8, 4, 2]   # N (minds per layer)
threshold: 1        # T (low)
temperature: 1.2    # P
decay: 0.05
```

```yaml
# ESFJ-ish
p_I: 0.0            # E
layers: [8, 8, 8]   # S
threshold: 7        # F (high)
temperature: 0.0    # J
decay: 0.3
```

The traits are continuous dials, not binary letters. The 16 types are just
corners of the space.

## 5. Evaluation

Avoid personality questionnaires, which measure the persona being played. Use
tasks where the theory makes a prediction:

| Dial | Task | Prediction |
|---|---|---|
| P | Multi-armed bandit | Higher T → more exploration, more regret early, may find the better arm |
| F | Inputs with small contradictory details | High θ ignores them; low θ catches them |
| I | Tasks with checkable errors | Higher `p_I` → more self-correction, higher latency. Different seeds of the same type should vary, but less than different types do. |
| N | Detail recall vs. abstraction/generalization | Narrower layers → better abstraction, worse literal recall |
| Decay | Multi-step tasks needing earlier facts | Slow decay → better retention |

Also track the cost of each config: latency, number of LLM calls, tokens.

## 6. Open questions

1. **Salience vs. confidence.** Should `w` mean how loud a thought is, how sure
   it is, or both? "There might be a tiger" is low confidence but very loud.
   Leaning: keep them separate, and have the F threshold act on salience.
2. **Self-tagging.** Should looped-back thoughts carry `source: "self"`? Real
   brains tag them, and when the tag fails, people can hear their own inner
   speech as an outside voice. Trust in each source could be another dial.
3. **How many minds** per layer, how the input is split among the outer minds,
   and what each mind's prompt is.
4. **How loosely the LLM groups thoughts.** Grouping is done by the LLM, so
   loose grouping means more abstraction. Keep its instructions fixed across
   configs so that this doesn't become a hidden N dial.
5. **Initial weights.** Where outer minds get their first weights from the
   world. Everything after that is summed by code, but the starting weights
   come from an LLM, which has its own built-in personality underneath. How
   much does that leak through?
6. **Which Gemma size**, and where it runs (local through Ollama, or a Colab GPU).
7. **Two Feeling models** came up in the conversation: a high threshold, and
   weighting others' states (`V_total = V(self) + α·V(other)`). They predict
   different things. The threshold version was chosen as the main one.

## 7. Caveats carried over from the conversation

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
