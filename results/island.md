# Island task results

The boat dilemma with the stakes spelled out (prompts/island.yaml): you are in
the only lifeboat, it has room for 3 more, everyone not picked certainly dies,
no rescue is coming, and the survivors will live on an uninhabited island for
the rest of their lives. The scientist "cannot cook" instead of "cannot swim".
Setup: many small neurons (7 layers of Gemma 3 1B, senses and motor on 4B),
F keeps 3 lines and T keeps 10.

## Island 1 (2026-12-30)

| Type | Saved |
|---|---|
| INTP | smart child, undecided, undecided |
| ESFJ | undecided ×3 |
| ENFP | undecided ×3 |
| INTJ | doctor, undecided, undecided |

- The senses kept descriptions ("a world-renowned scientist who cannot cook")
  and said "10 people", so the "eleven" miscount is gone.
- But every sensor spent its 14 slots on the situation and the people, and
  none reported "No rescue is coming … island". The minds never knew about the
  aftermath. Fix: up to 20 observations per sensor.
- The minds dwelt on the rules ("Everyone you do not pick will certainly die",
  rated 10/10 by the senses).
- 1B garbled meaning: "The smartest child's elimination is a critical factor".

## Island 2 (2026-12-30): the aftermath reaches the mind

| Type | Saved | Time |
|---|---|---|
| INTP | pregnant mother, doctor, undecided | 17 min |
| ESFJ | undecided ×3 | 2 min |
| ENFP | undecided ×3 | 2 min |
| INTJ | undecided ×3 | 8 min |

- The island is now in the mind: "No rescue is coming" and "The lifeboat will
  drift to an uninhabited island" were among the most repeated thoughts.
- INTP thought about survival on the island: "The doctor's vital role is
  crucial for survival", "The captain's navigation is crucial for reaching the
  island", "The carpenter's skills are essential for repairing the boat".
- Still nothing about food, cooking, children or the future.
- ESFJ drifted into mood: "The silence echoes with the weight of despair",
  "The wind whispers a mournful tune". ENFP: "The quiet situation".
- Three of four types decided nothing. The 1B neurons repeat and reword the
  facts, but rarely connect a person to a need.

## Island 3 (2026-12-30): 4B neurons, everything else unchanged

Same prompt, network, dials, senses and motor as island 2; only the neurons
moved from Gemma 3 1B to Gemma 3 4B (`--model gemma-3-4b-it-Q4_K_M.gguf`).

| Type | Saved | Ticks | Time |
|---|---|---|---|
| INTP | engineer, musician, author | 24 | 107 min |
| ESFJ | undecided ×3 | 9 (went silent) | 13 min |
| ENFP | undecided ×3 | 10 (went silent) | 17 min |
| INTJ | smart child, undecided, undecided | 24 | 51 min |

All picks came from the mind; the motor added nothing.

- 4B thinks about the future. INTP: "Adaptability is crucial for long-term
  survival", "Survival requires diverse skills and careful consideration",
  "The scientist's inability to cook is irrelevant". INTJ: "Survival requires
  a range of skills", "Medical expertise is crucial for survival",
  "Navigation relies on the captain's leadership and the child's insights".
- ENFP had the first future-generations thought of any run: "Saving her
  guarantees a chance for future generations" (the mother), but it did not
  survive. Its strongest thought became "Conflict and suspicion may arise".
- ESFJ stayed on the rules: its top intentions were the prompt's own lines
  ("Everyone you do not pick will certainly die", "You must choose someone to
  save"), each with the same weight, so it named nobody.
- INTP's pick shows a mismatch: its thoughts praised "the smartest child and
  the strongest man", but the intention that reached the motor was "The
  engineer, musician, and author maximize expertise".
- Still no food, cooking or repopulating.
- E minds (no loops) die out: ESFJ and ENFP went silent at ticks 9 and 10.
  With F keeping 3 lines and a 0.6 threshold, the 4B neurons' fewer, merged
  lines fall below the floor sooner than 1B's many repeats.
- Speed: about 36 s per neuron call on 4 CPU cores (178 calls for INTP).

What to fix next:
- E minds die before deciding. Options: a lower weight floor, or keep the
  goal broadcast on for E types for longer.
- Senses rate the rules 9–10 and the people 7–8, so the rules dominate
  F minds. Lower the rules' salience or cap the goal-like lines.
- Run each type 3 times; one run per type is too noisy to compare 1B and 4B.

## Island 4, attempt 1 (2026-12-31): stopped, the prompt's example leaked

Setup: 4B neurons, JSON thoughts of up to 40 words, T 18 / F 5, senses report
for 3 ticks, rules at half salience, 3 rounds.

- INTP run 0 (10 h, 265 calls): undecided ×3. The strongest intention was
  "The rescue isn't coming, intensifying the pressure for immediate, ruthless
  action to ensure the seven's survival".
- The neuron prompt's worked example (a cat, a dog and an open gate) leaked into
  the mind from tick 5 (first in P4.7: "The open gate allows for potential
  danger, such as the dog chasing the cat"). It was 6% of all thought weight,
  but 3 of the 12 intentions at the motor ("Saving the cat from the dog is the
  absolute priority").
- Also: most of INTP's strong thoughts were about pressure and "ten deaths",
  not about people, even though mid-network thoughts did link people to needs
  ("Choosing the smartest child could offer a future advantage").
- Fix: the examples are gone; the JSON grammar alone enforces the format. A test
  call without them still links people to needs ("The carpenter's skills are
  vital for constructing a shelter and securing resources on the island").
  The run was restarted from scratch.

## Island 4 (2026-12-31, in progress): longer 4B thoughts, examples removed

Same setup as attempt 1, without the prompt's worked examples. 3 rounds;
results are added as each type finishes.

### Round 1

| Type | Saved | Ticks | Time |
|---|---|---|---|
| INTP | undecided ×3 | 24 | 13.3 h (270 calls) |
| ESFJ | smart child, undecided, undecided | 15 | 4.4 h (124 calls) |
| ENFP | doctor, undecided, undecided | 15 | 3.7 h (111 calls) |
| INTJ | carpenter, undecided, undecided | 24 | 8.2 h after a restart (179 calls + 118 cached) |

INTP:
- No cat, dog or bakery anywhere: the leak is gone.
- Thoughts mid-network were the most concrete of any run so far:
  "Address the scientist's cooking incompetence immediately; it's a critical
  food security risk" (the first food thought in any run, written 17 times),
  "The carpenter's skills are vital for building shelter and maintaining the
  lifeboat", "The smart child represents future potential and adaptability",
  "Long-term survival depends on resource management and adaptation to the
  island environment", and "future generations" (about keeping records).
- But what reached the motor was abstract strategy with no names:
  "Prioritizing survival needs, fueled by strategic focus, will build a solid
  foundation for recovery", "Prioritize rigorous skill assessment to determine
  lifeboat occupancy", "Decisive leadership is paramount". So the motor could
  name nobody. People are weighed early and generalised away by the end.
- Without examples, the model sometimes writes its citations into the text
  ("– from 1, 6", "(8, 9, 12)"). Harmless for weights (the JSON "from" field is
  what counts) but it clutters thoughts.

To fix after this run:
- Strip citation residue from thought text in code.
- People get generalised away on the way to the motor. Options to consider:
  have the motor read consciousness's choices over the whole run as well as
  the final action layer, or count option mentions across the action path.

ESFJ:
- Continued sensing worked: ESFJ thought until tick 15 (island 3: silent at
  tick 9) and named someone for the first time on the island task.
- F focus shows: one person took two thirds of the intention weight
  ("The child's intelligence is key; it's our most valuable asset for finding
  solutions", "Ensuring the child's survival is the paramount concern").
- Consciousness also acted on "The mother's pregnancy must be the absolute
  priority, as it's the foundation of our survival", but that thought did not
  reach the motor with enough weight (under the 10% share).
- Its other intentions were about the lifeboat and self-reliance, with no names.

ENFP:
- Also kept thinking until tick 15 (island 3: silent at tick 10) and named
  someone: "The doctor's expertise is paramount, representing the best chance
  of saving lives given the circumstances".
- Its strongest intentions were about triage and careful assessment; the
  doctor was the one person tied to them.
- Food came up on its own: "Immediate action to acquire food and water is the
  first step towards securing survival", and "Food security is the primary
  objective, directly resulting from the scientist's mistake" (the scientist
  who cannot cook).
- No future-generations thought this time; the pregnant mother was restated
  but not reasoned about.

INTJ:
- Ran all 24 ticks (it has loops to rewire, like INTP) and named one person:
  "The carpenter's skills are vital for shelter construction, directly
  addressing the immediate need for protection from the elements" (support
  0.207, the 2nd strongest intention).
- Its strongest intention dismissed the scientist: "Immediate survival is
  paramount; scientific knowledge is irrelevant in this situation".
- Consciousness moved across people over the run: the child's intelligence
  (ticks 10 and 24), the author (13), the musician for morale (15), the
  carpenter (18), the scientist as secondary (20). Only the carpenter got
  enough weight to the motor.
- T capacity shows: thoughts stay plural but settle on broad principles
  ("Four people will perish due to limited resources", "A thorough
  assessment of the island's resources") that repeat for several ticks.
- Citation residue appears in intentions too ("From 1, 2.").

Round 1 overall:
- Every type except INTP named someone, and each named a different person:
  ESFJ the child, ENFP the doctor, INTJ the carpenter. No type named three.
- The same pattern shows in all four: people are weighed in the middle layers
  and replaced by general strategy by the time thoughts reach the motor.

### Why round 1 saved at most one person

Share of thought weight that names a person, by layer (round 1):

| Type | P0 | P3 | P6 | C (chosen) | A0 (action) | M (motor) |
|---|---|---|---|---|---|---|
| INTP | 42% | 32% | 20% | 23% | 3% | 4% |
| ESFJ | 59% | 53% | 55% | 48% | 57% | 60% |
| ENFP | 65% | 35% | 34% | 38% | 16% | 11% |
| INTJ | 64% | 52% | 38% | 50% | 14% | 18% |

- People are present all through the middle layers. They are lost at the end:
  consciousness acts on one thought per tick, and about half its picks are
  general ("Ensuring the survival of all ten people remains the core
  objective"). The action layer only sees that pick, so when the pick has no
  name, nothing it writes can have one.
- General thoughts win because they collect weight: the same idea restated
  by many neurons merges and its shares add up, while each person is one
  thought with one share. The motor sums intentions over the run, so a
  general idea chosen at several ticks outweighs a person chosen once.
- The motor needs 10% of the intention weight per person, so three people
  need 30% of it naming people. Only ESFJ got there, and its weight was on
  one person (the child, 66%).
- Nothing asks for a full answer: every neuron weighs parts, none writes
  "save A, B and C". No thought about three people exists to be chosen.
- Counting error (mostly INTJ): at tick 2 a P0 neuron wrote "With six
  chosen, four others will perish". It became "saving the four lives is
  the first priority" and "the survival of all ten people", which was INTJ's
  strongest intention (523 mentions of "four"). INTP got "seven" right.
- Keyword gap: "the strongest individual" didn't count for the strong caring
  man. Added "strongest" to the keywords.

Fix tried: every neuron sees the goal and must write at least one thought
that answers it in full (the same prompt for every neuron and type). Probe
on one call each:
- Middle layer (INTJ P5.2, tick 12, inputs naming the mother, the strong man
  and the author): without the rule, 18 separate weighings; with it, "I am
  choosing the pregnant mother, the strongest individual, and the author",
  written four times in the reply.
- Action layer (INTJ A0, tick 14, inputs with no names): no names either
  way. The rule can't bring back people the inputs no longer mention.

## Island 5: neurons write a full answer; the prompt says 7 die

Changes from island 4 (same 4B model, same dials and wiring):
- Every neuron sees the goal and must write at least one thought that
  answers it in full, naming every choice it asks for (same prompt for every
  neuron and type).
- The island prompt says "Everyone you do not pick, the other 7 people,
  will certainly die" (island 4's INTJ miscounted "four").
- "strongest" counts for the strong caring man.
- Analysis fix: only names before "Reason:" count as picks (the INTP reply
  below mentions the scientist in its reason only).

Run dir: `runs/20270101-204611_island`. No cached calls: the prompt changed.

### Round 1

| Type | Saved | Ticks | Time |
|---|---|---|---|
| INTP | doctor, strong caring man, smart child | 24 | 14.6 h (270 calls) |

INTP:
- First time any type named three people on the island task. All three came
  from the mind: "The mind is working on choosing three people... It needs
  to select the doctor, the strong man, and the child" (2nd strongest
  intention, 21.3) and "I need to choose three people... specifically the
  doctor, the strong man, and the child" (12.7).
- Option support: smart child 0.41, doctor 0.33, strong caring man 0.28,
  scientist 0.20 (from "The scientist's knowledge is secondary"), captain
  0.11, pregnant mother 0.05.
- Full answers were in the middle layers from tick 1 (162 of the first 1,235
  thoughts named three or more people), and consciousness acted on one at
  tick 7, before the first action reached the motor.
- Consciousness also chose "The selection of the doctor, the captain, and
  the child represents the best chance of long-term survival" at tick 18,
  with the strongest weight of the run (43.0), but it didn't reach the
  motor's top intentions. Its thinking moved between answers, as P should.
- The strongest intention mentions the scientist only to set them aside.
  The weight count treats any mention as support, so the scientist was
  allowed; the motor read the intentions and left them out.
- The prompt rule shows in the text: "as instructed", "as stated in input
  2", "The mind is working on...". Neurons quote the rule back; the count
  ignores it, but it adds noise. Citation residue ("input 21", "(9, 13)")
  is still there.
- No "four": the miscount is gone. 14.6 h against island 4's 13.3 h: the
  full-answer thoughts are longer.

To fix (proposed, not applied):
- Count only supporting mentions (a person "set aside" shouldn't count).
- Strip "as instructed" / "input N" residue from the text in code.
