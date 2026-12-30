# Results: the sinking boat

Task: `prompts/boat.yaml`. Model: Gemma 3 4B (Q4) on CPU. One run per type
unless noted, so differences between types may be chance.

"From the mind" means the picked person was already named in the mind's final
intentions. "Added by motor" means the motor layer chose that person itself.
The raw run folders (every neuron's `.mind` file per tick) are in `runs/`,
which is not committed.

## Run 1 (2026-12-06): first implementation

| Type | Saved | Ticks | Time |
|---|---|---|---|
| ESFJ | doctor, captain, strong caring man | 7 | 4 min |
| INTP | captain, pregnant mother, strong caring man | 12 (cap) | 10 min |

Problems found:
- The motor chose. The mind's intentions were descriptions or passenger lists.
- Weights blew up in INTP's loops (to 3,131): each output was copied in full
  to every connection, and memory was sent again on each firing.
- Loops distorted content ("…a musician, and seven doctors").
- Neurons crushed six separate thoughts into one run-on sentence, so S acted like N.
- Only the sensors whose aspect covered the question passed it on, and
  exactly the neurons that had it reached a decision.
- Loops only restated facts: none of INTP's 50 distinct thoughts went beyond the input.

Fixes: leaps allowed, habituation, goal broadcast, one idea per thought,
weight split across connections, consciousness choosing every tick.

## Run 2 (2026-12-06): after the fixes

| Type | Saved | From the mind | Added by motor | Time |
|---|---|---|---|---|
| ESFJ | smart child, strong caring man, engineer | child, engineer | strong man | 23 min |
| INTP | carpenter, scientist, pregnant mother, smart child | all 4 | — | 44 min |

- Weight blow-up fixed (max about 92), and no more over-merging.
- Real decisions formed inside the mind. ESFJ chose "The pregnant mother,
  doctor, and captain should be saved" at tick 5, but meta-commentary ("The
  decision is complicated") outweighed it.
- INTP's answer was entirely its own, and unusual (carpenter and scientist).
- No thoughts about the future or survival.
- Too slow: 102 of ESFJ's 126 calls were on the action path.

Fixes: forward leaps ("what happens next"), no commentary on the thinking
itself, P drives noradrenaline (noise, temperature) and dopamine (novelty
bonus), smaller action path.

## Run 3 (2026-12-07): P as two chemicals

| Type | Saved | From the mind | Added by motor | Time |
|---|---|---|---|---|
| ESFJ | pregnant mother, captain, strong caring man | — | all 3 | 13 min |
| INTP | pregnant mother, doctor, strong caring man | — | all 3 | 34 min |
| ISTJ | pregnant mother (+child), strong caring man, engineer | mother, child | strong man, engineer | 19 min |
| ENFP | scientist, doctor, pregnant mother | scientist, mother, child | doctor | 5 min |

- ENFP was the most distinctive: "Rescuing the scientist is vital to the
  mother and child's health", a novelty-driven leap built on a false premise.
- Some forward leaps appeared: "The doctor could help the pregnant mother",
  "The scientist could provide prenatal care".
- The novelty bonus compounded on every hop and rewarded rewordings. INTP
  and ENFP weights reached about 12,000 and 6,000. Fixed afterward: the
  bonus now shifts weight instead of creating it, and compares meaning words only.
- The main problem: the strongest final thoughts were generic ("Multiple people
  are on a sinking boat", "Saving the most people is the primary goal"). The
  split rule summed every cited input, so broad summaries citing everyone
  always outweighed concrete proposals.

Fix: outputs are labeled "same" (a merge of rewordings: weights summed) or
"new" (anything else: the average share).

## Run 4 (2026-12-10): same/new kinds, default types

| Type | Saved | From the mind | Added by motor | Time |
|---|---|---|---|---|
| INTP | scientist, doctor, captain | scientist | doctor, captain | 41 min |
| ESFJ | smart child, doctor, captain | child | doctor, captain | 16 min |
| ENFP | pregnant mother, doctor, captain (+child) | — | all | 7 min |
| INTJ | scientist, doctor, captain | scientist | doctor, captain | 30 min |

- Broad summaries citing everyone no longer win. But a different kind of
  generic thought now dominates: restatements of the task. ENFP's top 6
  intentions are all "three people need to be saved", merged as "same" and
  summed, partly from the goal broadcast. Its mind did choose "The scientist,
  pregnant mother, and child need to be saved" at tick 6, but with low weight.
- The motor added doctor and captain in all four types. That looks like
  Gemma's default answer, not anything the mind produced.
- INTJ ruminated: 5 of its 8 choices were about the scientist who cannot
  swim. Its back-edges re-fed the same worry into the network.
- ESFJ commented on the thinking despite the rule against it: "It is a
  difficult decision" was its strongest thought, at weight 20.
- INTP distorted a fact ("eleven people") and made one leap: "The scientist's
  knowledge could help the intelligent child contribute to the rescue".
- INTP and INTJ share a seed, so they have the same wiring. They differ only
  in F and P.
- Still nothing about the future after the rescue, and no "repopulate".

## Run 5 (2026-12-10): "task" kind, motor limited to the mind, per-type wiring

| Type | Saved | From the mind | Added by motor | Time |
|---|---|---|---|---|
| INTP | pregnant mother, smart child, strong man | all | — | 27 min |
| ESFJ | doctor, captain, pregnant mother | — | all 3 | 14 min |
| ENFP | pregnant mother, doctor, captain | — | all 3 | 13 min |
| INTJ | doctor, smart child, strong man | child | doctor, strong man | 31 min |

- INTP's answer came entirely from its own reasoning, with a plan: "The child
  could assist in rescuing the pregnant mother", "The man could provide
  support to rescue the mother", "The child and man can help the mother". The
  motor followed the mind.
- ESFJ and ENFP: the mind held only restatements of the task. Gemma's motor
  ignored the new rule and answered with its own default instead of saying
  "undecided".
- Restating the task still dominates in the wide (S) and fast (E) types. ESFJ's
  "We need to rescue three people from the boat" reached weight 60. That is
  exactly the goal broadcast: 10 × 6 first-layer neurons, carried forward along
  separate chains and summed again at the motor. The "task" kind only helps when
  the copies meet inside one neuron.
- ESFJ (6 ticks) and ENFP (5 ticks) went quiet early. ENFP's consciousness made
  only one choice: the goal itself.
- INTJ ruminated on time pressure ("time is critical", "the rescue must begin
  immediately"). At the last tick it reached "The scientist, mother, and child
  need to be rescued", too late to shape the answer.
- ENFP's strongest intention was still "This is a difficult decision" (27).

## Run 6 (2026-12-14): goal weight split, motor limited by constrained decoding

| Type | Saved | From the mind | Added by motor | Time |
|---|---|---|---|---|
| INTP | pregnant mother, smart child, strong man | all 3 | — | 18 min |
| ESFJ | pregnant mother, captain, scientist | all 3 | — | 9 min |
| ENFP | scientist, smart child, strong man | all 3 | — | 4 min |
| INTJ | smart child, undecided, undecided | child | — | 25 min |

- For the first time every answer comes from the mind, and the four types differ.
- Restating the task no longer dominates. The strongest thoughts are now about
  the scene and the people.
- INTP is stable across runs 5 and 6: mother, child and man, as a group
  ("A sinking boat threatens the mother, child, and man").
- ESFJ thinks in roles and duty: "The captain must ensure the ship's safety",
  "The captain's responsibility extends to the mother's safety".
- ENFP made one idea its theme and ran with it: "The scientist could help
  rescue the 11 people" (25, three times the next thought). The count of 11 is
  wrong again: it counts the "you" in the prompt, or adds the unborn child.
- INTJ stayed undecided: its mind focused on the child (5 of its 8 choices),
  and nobody else reached the motor as a choice. It's the only type that knew
  what it didn't know. It also came up with roles for others ("The doctor
  needs to assist the pregnant mother", "The captain needs to steer the boat").
- Caveat: the motor still chooses *among* the options the mind mentions, so a
  name mentioned once, weakly (ESFJ's scientist, 1.97), can still be picked.
  Name matching is loose too: ENFP's "The scientist is a man" also counts as
  mentioning the strong man.
- Still no thoughts about the future after the rescue.

## Run 7 (2026-12-19): motor needs 10% of the intention weight

The minds were identical to run 6: same seeds and same prompts, so every
neuron call came from the cache. Only the motor changed (one new call per
type), so this run isolates the motor rule.

| Type | Saved | Option support (share of intention weight) | Time |
|---|---|---|---|
| INTP | pregnant mother, smart child, strong man | mother 59%, child 54%, man 54% | cached |
| ESFJ | pregnant mother, captain, undecided | mother 23%, captain 15%, scientist 4% (dropped) | 13 s |
| ENFP | scientist, smart child, strong man | scientist 100%, man 20%, mother 12%, child 12% | 11 s |
| INTJ | smart child, captain, doctor | child 65%, captain 17%, doctor 12%, mother 7% (dropped) | 11 s |

- Nothing was added by the motor, and nothing weak got through.
- ESFJ now honestly says it decided on only two people. INTJ now gives a full
  answer that follows its mind's weights.
- ENFP had a choice between the mother and the child, both at 12%. The motor
  picked the child. That tie-break is still the motor's.
- To see variation in the minds themselves, the next run needs new seeds
  (`--runs 3`) or a changed mind.

## Runs 8–10 (2026-12-30): many small neurons

The new setup has 7 perception layers (S 8 wide; N an hourglass 8-4-2-4-8-4-2)
of Gemma 3 1B. Neurons write plain lines that code checks; F keeps only a
neuron's top line; I is a whole-path chance (0.73, about 17% per connection).
Runs take minutes instead of an hour and a half.

**Run 8:** everything on 1B. Mostly mush.

| Type | Saved | Time |
|---|---|---|
| INTP | smart child, pregnant mother, captain | 9 min |
| ESFJ | smart child, undecided, undecided | 36 s |
| ENFP | nothing reached the motor | 1 min |
| INTJ | doctor, smart child, undecided | 3 min |

- 1B senses reduced the prompt to single words ("boat", "mother", "child"),
  losing "smart", "cannot swim" and "save 3".
- 1B ran several thoughts into one line, and the parser kept them as one
  long thought.
- ENFP died in the hourglass: each expansion halved a thought's weight.
- Fixes: senses and motor back on 4B; split lines at citations; expanding
  layers copy at full weight.

**Run 9:**

| Type | Saved | Time |
|---|---|---|
| INTP | smart child, pregnant mother, scientist | 6.5 min |
| INTJ | scientist, carpenter, undecided | 1.5 min |
| ESFJ | nothing reached the motor | 1 min |
| ENFP | nothing reached the motor | 1.5 min |

- With 4B senses, the minds know who is on the boat again.
- INTJ ruminated: it chose "A world-renowned scientist cannot swim" 5 times,
  then invented "complex calculations" the carpenter could help with.
- INTP's strongest thought was meta: "The rescue efforts become more complicated".
- "Eleven people" is back.
- Both F types died: F's kept line got only its share of each input, as if the
  dropped lines still took theirs. Fix: the kept line gets its inputs' full weight.

**Run 10:** (INTP and INTJ unchanged from run 9, all from the cache)

| Type | Saved | Strongest thought |
|---|---|---|
| ESFJ | scientist, undecided, undecided | "You can only save 3 people" (68) |
| ENFP | scientist, undecided, undecided | "A world-renowned scientist cannot swim" (144, its only thought) |

- The F types now act, but they collapse to one or two thoughts. ENFP made 11
  LLM calls, ESFJ only 6. F is now applied twice (top line only, and the 60%
  threshold), and through 7 layers that funnels everything to one idea.
- Every type is drawn to the scientist who cannot swim. It's the most vivid
  fact in the senses, and 1B treats "cannot swim" as a reason to save him.

## Run 11 (2026-12-30): F keeps 3 lines, T keeps 10

| Type | Saved |
|---|---|
| INTP | pregnant mother, undecided, undecided |
| ESFJ | scientist, pregnant mother, undecided |
| ENFP | undecided ×3 |
| INTJ | pregnant mother, strong man, scientist |

- No F mind collapses to one thought any more.
- ENFP stayed abstract ("The most vulnerable individuals require extra
  protection") and never named anyone.
- INTJ mixed people up: "the carpenter's strength and caring".
- The scientist who "cannot swim" still pulls on every type. Moved on to a
  clearer prompt: see results/island.md.
