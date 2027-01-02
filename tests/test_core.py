import random

from mbti_llm.config import Fixed, Personality, corner
from mbti_llm.llm import EchoLLM
from mbti_llm.mind import Thought
from mbti_llm.network import Mind, forward_map
from mbti_llm.neuron import split_rule, threshold_and_cap
from mbti_llm.senses import sense


def test_split_rule_conserves_weight_and_passes_uncited():
    inputs = [Thought("hungry", 4), Thought("night", 6), Thought("empty fridge", 3)]
    # "same" merges conserve weight exactly...
    out = split_rule(inputs, [("go out for food", [0, 2], "same"), ("late and hungry", [0, 1], "same")])
    w = {t.text: t.w for t in out}
    assert w["go out for food"] == 4 / 2 + 3
    assert w["late and hungry"] == 4 / 2 + 6
    assert abs(sum(w.values()) - 13) < 1e-9
    # ...while "new" thoughts take the average share, so weight never grows.
    out = split_rule(inputs, [("go out for food", [0, 2], "new"), ("late and hungry", [0, 1], "new")])
    assert sum(t.w for t in out) <= 13


def test_uncited_input_is_passed_through_not_dropped():
    inputs = [Thought("a", 2), Thought("b", 5)]
    out = split_rule(inputs, [("a again", [0])])
    assert {t.text for t in out} == {"a again", "b"}


def test_threshold_is_relative_and_capped():
    ts = [Thought(str(i), float(i)) for i in range(1, 11)]
    kept = threshold_and_cap(ts, rel_threshold=0.6, floor=0.5, capacity=3)
    assert [t.w for t in kept] == [10, 9, 8]


def test_forward_map():
    assert forward_map(6, 3, 5) == [2]
    assert forward_map(3, 6, 1) == [2, 3]
    assert forward_map(6, 6, 4) == [4]


def test_wiring_is_fixed_by_seed_and_E_has_no_loops():
    llm = EchoLLM()
    a = Mind(corner("INTP", seed=3), llm).wiring_summary()
    b = Mind(corner("INTP", seed=3), llm).wiring_summary()
    assert a == b
    e = Mind(corner("ESTJ"), llm).wiring_summary()
    assert all(kind == "fwd" for edges in e.values() for _, kind in edges)


def test_high_p_I_creates_loops_but_keeps_a_path_forward():
    llm = EchoLLM()
    mind = Mind(Personality(p_I=1.0, layers=[4, 2, 1]), llm)
    w = mind.wiring_summary()
    assert any(kind == "back" for edges in w.values() for _, kind in edges)
    for layer in mind.neuron_layers:
        srcs = [s for s in w if s.startswith(layer + ".")]
        assert any(kind == "fwd" for s in srcs for _, kind in w[s])


def test_end_to_end_offline_runs_and_reaches_motor():
    llm = EchoLLM()
    fixed = Fixed()
    sensed = sense("A boat is sinking. Save three people. The captain can sail.", llm, fixed)
    for t in ["ESTJ", "INFP"]:
        res = Mind(corner(t), llm, fixed).run(sensed, "Name 3 people.")
        assert res.first_motor_tick is not None
        assert res.ticks <= fixed.max_ticks
        assert res.reply


def test_J_is_deterministic_P_varies():
    llm = EchoLLM()
    mind_j = Mind(Personality(P=0.0), llm)
    ts = [Thought("a", 5), Thought("b", 4), Thought("c", 3)]
    picks_j = {mind_j._choose(ts, random.Random(s)).text for s in range(50)}
    assert picks_j == {"a"}
    mind_p = Mind(Personality(P=1.5), llm)
    picks_p = {mind_p._choose(ts, random.Random(s)).text for s in range(50)}
    assert len(picks_p) > 1


def test_habituation_weakens_repeats_and_rewordings():
    from mbti_llm.neuron import Habituation
    h = Habituation(0.5, 0.8)
    first = h.apply([Thought("A doctor is on the boat", 8)])
    again = h.apply([Thought("a doctor is on the boat.", 8)])
    new = h.apply([Thought("The survivors will need medical care", 8)])
    assert first[0].w == 8 and again[0].w == 4 and new[0].w == 8


def test_fan_out_splits_weight_so_loops_cannot_grow_it():
    llm = EchoLLM()
    fixed = Fixed()
    sensed = sense("A boat is sinking. Save three people. The captain can sail.", llm, fixed)
    res = Mind(Personality(p_I=0.6, layers=[4, 2, 1], decay=0.0), llm, fixed).run(sensed, "x", goal="Pick 3")
    total_in = sum(t.w for s in sensed for t in s) + 10 * 4
    # The motor deliberately accumulates over the run; what must not grow is weight inside loops.
    assert all(c["w"] <= total_in for c in res.choices)


def test_novelty_detector_boosts_new_thoughts_not_repeats():
    from mbti_llm.neuron import NoveltyDetector
    nd = NoveltyDetector()
    nd.observe([Thought("A doctor is on the boat", 6)])
    nd.end_tick()
    old, new = nd.boost([Thought("A doctor is on the boat", 6),
                         Thought("Survivors could rebuild a community", 6)], beta=2.0)
    assert new.w > 5 * old.w                    # weight shifts toward the novel thought...
    assert abs(old.w + new.w - 12) < 1e-9       # ...without creating any


def test_rewording_is_not_novel():
    from mbti_llm.neuron import NoveltyDetector
    nd = NoveltyDetector()
    nd.observe([Thought("The selection process is critical for survival", 6)])
    nd.end_tick()
    assert nd.novelty("Selection process is critical to survival") < 0.05


def test_P_zero_means_temperature_zero_and_no_bonus():
    from mbti_llm.neuron import NoveltyDetector
    nd = NoveltyDetector()
    out = nd.boost([Thought("brand new idea", 3)], beta=0.0)
    assert out[0].w == 3


def test_same_sums_but_new_averages_so_summaries_cannot_hoard():
    inputs = [Thought("doctor on board", 6), Thought("captain on board", 6),
              Thought("child on board", 6), Thought("it's late", 4), Thought("it is late", 4)]
    out = split_rule(inputs, [
        ("Many people are on the boat", [0, 1, 2], "new"),
        ("Save the doctor and the child", [0, 2], "new"),
        ("It is late", [3, 4], "same"),
    ])
    w = {t.text: t.w for t in out}
    assert w["It is late"] == 8                        # agreement adds up
    assert w["Many people are on the boat"] == (3 + 6 + 3) / 3   # summary is only average-strong
    assert w["Save the doctor and the child"] == 3


def test_task_restatements_average_instead_of_summing():
    inputs = [Thought("We must choose 3 people", 10.0, "world"), Thought("Three people must be picked", 10.0, "world")]
    same = split_rule(inputs, [("Three people must be chosen", [0, 1], "same")])
    task = split_rule(inputs, [("Three people must be chosen", [0, 1], "task")])
    assert same[0].w == 20.0
    assert task[0].w == 10.0


def test_types_get_their_own_wiring():
    llm = EchoLLM()
    assert corner("INTP").seed != corner("INTJ").seed
    assert corner("INTP").seed == corner("intp").seed
    assert Mind(corner("INTP"), llm).wiring_summary() != Mind(corner("INTJ"), llm).wiring_summary()


def test_mentions_whole_words():
    from mbti_llm.network import mentions
    assert mentions("The man could help", ["man"])
    assert not mentions("Many people are on the boat", ["man"])
    assert not mentions("The woman is pregnant", ["man"])
    assert mentions("The children are scared", ["child"])
    assert mentions("The child's mind", ["child"])


class _CheatingMotor(EchoLLM):
    """Ignores the allowed list, like a small model ignoring a prose rule."""
    def _generate(self, prompt, schema, temperature, seed, max_tokens=None):
        if "choices" in schema.get("properties", {}):
            return {"choices": ["captain", "doctor", "doctor"], "reason": "r"}
        return super()._generate(prompt, schema, temperature, seed)


def test_motor_names_only_options_the_mind_mentions():
    options = {"doctor": ["doctor"], "captain": ["captain"], "child": ["child"]}
    mind = Mind(corner("ESTJ"), _CheatingMotor(cache_path=None))
    reply, _ = mind._motor([Thought("The doctor must be saved", 5.0, "self")], "Name 3.", options, 3)
    assert reply.startswith("Save: doctor, undecided, undecided.")
    reply, _ = Mind(corner("ESTJ"), EchoLLM(cache_path=None))._motor(
        [Thought("Save the child and the doctor", 5.0, "self")], "Name 3.", options, 3)
    assert reply.startswith("Save: doctor, child, undecided.")


def test_goal_weight_is_split_across_the_first_layer():
    fixed = Fixed()
    mind = Mind(corner("ESTJ"), EchoLLM(cache_path=None), fixed)
    seen = []
    for n in mind.neurons.values():
        if n.name.startswith("P0"):
            orig = n.fire
            def spy(*a, _n=n, _orig=orig, **k):
                seen.extend(t.w for t in _n.inbox if t.text == "Pick 3")
                return _orig(*a, **k)
            n.fire = spy
    mind.run([[]] * fixed.sensors, "x", goal="Pick 3")
    assert len(seen) == mind.widths["P0"]
    assert abs(sum(seen) - fixed.goal_weight) < 1e-9


def test_motor_ignores_weakly_mentioned_options():
    options = {"doctor": ["doctor"], "captain": ["captain"], "scientist": ["scientist"]}
    mind = Mind(corner("ESTJ"), EchoLLM(cache_path=None))
    thoughts = [Thought("The doctor must be saved", 10.0, "self"),
                Thought("The captain steers the boat", 5.0, "self"),
                Thought("A scientist might help", 0.6, "self")]   # under 10% of the weight
    reply, _ = mind._motor(thoughts, "Name 3.", options, 3)
    assert reply.startswith("Save: doctor, captain, undecided.")
    assert mind.last_support["scientist"] < mind.fixed.motor_min_share


def test_parse_plain_lines():
    from mbti_llm.neuron import parse_lines
    text = "1. The dog may chase the cat [1, 2]\n- A cat is in the garden (from 1 and 4).\nNo citation here\nOut of range [9]"
    assert parse_lines(text, 4) == [("The dog may chase the cat", [0, 1]), ("A cat is in the garden", [0, 3])]


def test_code_decides_same_vs_new():
    from mbti_llm.neuron import output_kind
    cats = [Thought("A cat is in the garden", 1.0, "world"), Thought("There is a cat in the garden", 1.0, "world")]
    mixed = [Thought("The doctor is on the boat", 1.0, "world"), Thought("A child is crying", 1.0, "world")]
    assert output_kind("A cat is in the garden", cats, 0.5) == "same"
    assert output_kind("The doctor is on the boat and a child is crying", mixed, 0.5) == "new"
    assert output_kind("A cat is in the garden", cats[:1], 0.5) == "new"


class _Lines(EchoLLM):
    def _generate(self, prompt, schema, temperature, seed, max_tokens=None):
        if "thoughts" in schema.get("properties", {}):
            return {"thoughts": [{"text": "Most important", "from": [1]}, {"text": "Second", "from": [2]},
                                 {"text": "Third", "from": [3]}]}
        return super()._generate(prompt, schema, temperature, seed)


def test_F_keeps_only_the_top_line():
    from mbti_llm.neuron import Neuron
    fixed = Fixed()
    inputs = [Thought(f"input {i}", 5.0, "world") for i in range(3)]
    for top, expect in [(0, {"Most important", "Second", "Third"}), (1, {"Most important"})]:
        n = Neuron("P0.0", _Lines(cache_path=None), Personality(top_lines=top, threshold=0.0), fixed, random.Random(0))
        n.inbox = list(inputs)
        assert {t.text for t in n.fire()} == expect


def test_I_is_a_whole_path_chance():
    llm = EchoLLM(cache_path=None)
    deep = Mind(Personality(p_I=0.73, layers=[8] * 7), llm)
    shallow = Mind(Personality(p_I=0.73, layers=[6, 6, 6]), llm)
    for m, depth in [(deep, 7), (shallow, 3)]:
        assert abs(1 - (1 - m.loop_share) ** depth - 0.73) < 1e-9
    assert deep.loop_share < shallow.loop_share


def test_untrustworthy_citations_are_trimmed():
    from mbti_llm.neuron import trusted_cites
    ins = [Thought("The scientist cannot swim", 1, "world"), Thought("The boat is sinking", 1, "world"),
           Thought("A doctor is on board", 1, "world")]
    assert trusted_cites("The scientist cannot swim", [0, 1, 2], ins) == [0]
    assert trusted_cites("Help will come soon", [1, 2], ins) == [1, 2]   # a pure leap keeps its citations


def test_run_on_lines_are_split_at_citations():
    from mbti_llm.neuron import parse_lines
    text = "A boat sinking endangers the child [1, 3] The child is most at risk [4]. The scientist might help"
    assert parse_lines(text, 4) == [("A boat sinking endangers the child", [0, 2]), ("The child is most at risk", [3])]


def test_expanding_layer_copies_at_full_weight():
    fixed = Fixed()
    mind = Mind(Personality(layers=[2, 4], threshold=0.0, decay=0.0), EchoLLM(cache_path=None), fixed)
    seen = {}
    for n in mind.neurons.values():
        if n.name.startswith("P1"):
            orig = n.fire
            def spy(*a, _n=n, _orig=orig, **k):
                seen.setdefault(_n.name, [t.w for t in _n.inbox])
                return _orig(*a, **k)
            n.fire = spy
    mind.run([[Thought("x", 4.0, "world")], [Thought("y", 4.0, "world")]], "x")
    assert seen and all(ws and max(ws) == 4.0 for ws in seen.values())


def test_F_top_line_gets_its_inputs_full_weight():
    from mbti_llm.neuron import Neuron
    class _Shared(EchoLLM):
        def _generate(self, prompt, schema, temperature, seed, max_tokens=None):
            return {"thoughts": [{"text": "Top idea", "from": [1, 2]}, {"text": "Lesser idea", "from": [1]},
                                 {"text": "Other", "from": [2]}]}
    n = Neuron("P0.0", _Shared(cache_path=None), Personality(top_lines=1, threshold=0.0), Fixed(), random.Random(0))
    n.inbox = [Thought("a b", 4.0, "world"), Thought("c d", 6.0, "world")]
    out = n.fire()
    assert [t.text for t in out] == ["Top idea"] and out[0].w == 5.0   # average of 4 and 6, not of their thirds


def test_parse_thoughts_reads_json_and_skips_bad_citations():
    from mbti_llm.neuron import parse_thoughts
    reply = {"thoughts": [{"text": "  The doctor  can treat injuries. ", "from": [1, 3]},
                          {"text": "No source", "from": [9]}, {"text": "", "from": [1]}, "junk"]}
    assert parse_thoughts(reply, 3) == [("The doctor can treat injuries.", [0, 2])]
    assert parse_thoughts({"thoughts": [{"text": "x" * 500, "from": [1]}]}, 1, 300)[0][0] == "x" * 300


def test_sensed_rules_count_less():
    from mbti_llm.senses import sense
    class _Sensor(EchoLLM):
        def _generate(self, prompt, schema, temperature, seed, max_tokens=None):
            return {"observations": [{"text": "Pick only 3", "salience": 10, "kind": "rule"},
                                     {"text": "A doctor", "salience": 8, "kind": "scene"}]}
    fixed = Fixed()
    s = sense("short text", _Sensor(cache_path=None), fixed)[0]
    assert [t.w for t in s] == [10 * fixed.rule_weight, 8.0]


def test_senses_keep_reporting_and_fade():
    fixed = Fixed()
    mind = Mind(corner("ESTJ"), EchoLLM(cache_path=None), fixed)
    got = []
    n0 = mind.neurons["P0.0"]
    orig = n0.fire
    def spy(*a, **k):
        got.append([t.w for t in n0.habituation.apply(list(n0.inbox))] if n0.inbox else [])
        n0.habituation.seen = n0.habituation.seen[:-len(n0.inbox)] if n0.inbox else n0.habituation.seen
        return orig(*a, **k)
    n0.fire = spy
    mind.run([[Thought("A doctor is here", 8.0, "world")]] * fixed.sensors, "x")
    sensed = [ws for ws in got if ws]
    assert len(sensed) >= fixed.sense_ticks          # one E mind, still fed after the first wave
    assert max(sensed[1]) < max(sensed[0])           # habituation fades the repeats


def test_neuron_prompt_carries_goal_only_when_given():
    from mbti_llm.prompts import neuron_prompt
    with_goal = neuron_prompt("1. x", 5, "Choose which 3 people to save.")
    assert "Choose which 3 people to save." in with_goal
    assert "name every choice it asks for" in with_goal
    plain = neuron_prompt("1. x", 5)
    assert "working on" not in plain and "{" not in plain.replace("{{", "").split("Reply as JSON only:")[0]


def test_option_check_ignores_names_in_the_reason():
    from types import SimpleNamespace
    from mbti_llm.run import option_check
    opts = {"doctor": ["doctor"], "scientist": ["scientist"]}
    res = SimpleNamespace(reply="Save: doctor, undecided, undecided. Reason: the scientist's knowledge is secondary.",
                          intentions=[{"text": "the doctor matters", "w": 1.0}])
    assert option_check(opts, res)["picked"] == ["doctor"]
