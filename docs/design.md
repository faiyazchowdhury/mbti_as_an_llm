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
| N: capacity k | Cap the file at k thoughts. The LLM merges thoughts into abstractions to fit, e.g. hungry + night + empty fridge → "Need to go out for food: 8". |
| I: loop count / strength | Feed the file back through minds n times before acting. E acts after one pass. |
| P: temperature T | Pick the thought to act on with `softmax(w / T)`. T → 0 always picks the heaviest (J). Higher T sometimes picks a weaker one (P). |
| Dopamine: decay d | Each tick, `w *= (1 - d)` unless the thought is reinforced. Slow decay = longer working memory. |

## 3. Layout: perception–action cycle

Minds sit in two chains that meet at consciousness:

- **Perception (inward):** world → outer₁ → outer₂ → … → inner → consciousness
- **Action (outward):** consciousness → inner → … → outer₂ → outer₁ → world

Recursion (I) is **not** one LLM talking to itself. It's connections from minds
on the action path back into the perception path, often to an earlier, outer
mind. The rehearsed action becomes new input instead of (or as well as) reaching
the world. This is roughly inner speech or an efference copy.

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

Where each dial lives:

| Dial | Location |
|---|---|
| I | Number and strength of action → perception loop-back connections |
| N | Capacity schedule going inward. N: e.g. 50 → 10 → 3. S: all wide, so consciousness sees near-raw detail. |
| F | Threshold θ on each connection |
| P | Temperature T at consciousness |
| Decay | Per mind, or global |

## 4. A personality is a config

One set of dials gives one type. Rough sketch:

```yaml
# INTP-ish
loops: 3            # I
capacity: [50, 10, 3]  # N
threshold: 1        # T (low)
temperature: 1.2    # P
decay: 0.05
```

```yaml
# ESFJ-ish
loops: 0            # E
capacity: [50, 50, 50] # S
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
| I | Tasks with checkable errors | More loops → more self-correction, higher latency |
| N | Detail recall vs. abstraction/generalization | Narrow capacity → better abstraction, worse literal recall |
| Decay | Multi-step tasks needing earlier facts | Slow decay → better retention |

Also track the cost of each config: latency, number of LLM calls, tokens.

## 6. Open questions

1. **Salience vs. confidence.** Should `w` mean how loud a thought is, how sure
   it is, or both? "There might be a tiger" is low confidence but very loud.
   Leaning: keep them separate, and have the F threshold act on salience.
2. **Self-tagging.** Should looped-back thoughts carry `source: "self"`? Real
   brains tag them, and when the tag fails, people can hear their own inner
   speech as an outside voice. Trust in each source could be another dial.
3. **How many minds** per chain, and what each one's prompt is.
4. **Who assigns weights?** The LLM writes them, but each LLM "neuron" has its
   own built-in personality underneath. How much does that leak through?
5. **Which LLM** for Level 1, and a small, cheap one for many calls per tick.
6. **Two Feeling models** came up in the conversation: a high threshold, and
   weighting others' states (`V_total = V(self) + α·V(other)`). They predict
   different things. The threshold version was chosen as the main one.

## 7. Caveats carried over from the conversation

The early Gemini answers overstated several things:

- o1-style reasoning is a learned habit (α′), not wired recursion.
- Temperature is a setting at generation time, not an inductive bias. (In this
  design it's applied by our own wiring, which is fine.)
- "L1 / pruned LLMs are more emotional" isn't a real finding. Pruned models do
  lose rare and subtle cases first and can become more biased.
- Predicting personality from brain wiring works only weakly (Openness best,
  and only modestly).
- Brian Little's Free Trait Theory does say acting against type has a cost.
  The burnout and immune system claims go beyond his work.

Real related work: Machine Mindset (PKU, MBTI fine-tuning with SFT + DPO),
role-played MBTI personas on bandit tasks, personality-guided code generation,
and activation-steering approaches to personality traits.
