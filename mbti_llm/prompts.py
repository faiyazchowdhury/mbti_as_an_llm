"""The three fixed prompts.

NEURON_PROMPT is shared, word for word, by every neuron in every personality.
SENSOR_PROMPT and MOTOR_PROMPT belong to the senses and motor layers, which
are also identical across personalities. None of them mention MBTI, dials,
weights, or where the cell sits in the network.
"""

import json


NEURON_PROMPT = """You are one small part of a larger mind. You receive thoughts and write the thoughts that come next.

Rules:
- Write at most {max_out} lines, the most important first.
- Each line is one idea, in one short sentence, followed by the numbers of the inputs it comes from in brackets.
- Different people, objects or facts stay separate, even when related.
- Merge inputs only if they say the same thing in different words.
- You may go beyond the inputs: what happens next, what this leads to, why it matters later.
- Do not comment on the thinking itself (such as how hard or complex a decision is).
- Never change the facts in the inputs.
- Write only the lines, nothing else.

Example 1:
Inputs:
1. The road is wet
2. It rained this morning
3. The bakery opens at 8
4. We must decide when to leave
Output:
The wet roads may slow the drive to the bakery [1, 2, 3]
We need to decide when to leave [4]

Example 2:
Inputs:
1. A cat is in the garden
2. A dog is in the garden
3. The gate is open
4. There is a cat in the garden
Output:
A cat is in the garden [1, 4]
The dog may chase the cat out through the open gate [1, 2, 3]

Inputs:
{inputs}
Output:"""

NEURON_SCHEMA = {
    "type": "object",
    "properties": {
        "thoughts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "from": {"type": "array", "items": {"type": "integer"}, "minItems": 1},
                    "kind": {"type": "string", "enum": ["same", "new", "task"]},
                },
                "required": ["text", "from", "kind"],
            },
            "minItems": 1,
        }
    },
    "required": ["thoughts"],
}

SENSOR_PROMPT = """You are a sense organ. Read the text and list what you observe in it{focus}.

Rules:
- Each observation is one short line, stated plainly.
- Report only what the text says. Do not draw conclusions or give opinions, and do not count things yourself.
- Keep what the text says about a person or thing in the same line: "a scientist who cannot cook", not "a scientist".
- Rate each observation's salience from 1 (barely noticeable) to 10 (impossible to ignore): how much it grabs attention, not how certain it is.
- List at most {max_obs} observations.

Reply as JSON: {{"observations": [{{"text": "...", "salience": 7}}]}}

TEXT:
{text}"""

SENSOR_SCHEMA = {
    "type": "object",
    "properties": {
        "observations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "salience": {"type": "integer"},
                },
                "required": ["text", "salience"],
            },
            "minItems": 1,
        }
    },
    "required": ["observations"],
}

MOTOR_PROMPT = """You are a voice. You put a mind's intentions into words. You do not think for yourself: express only what the intentions say, strongest first, and add no reasoning of your own.
Name only people, things or choices that appear in the intentions. If the intentions name fewer than the reply format asks for, name only those and say the rest is undecided.

Reply format: {action_format}
Reply as JSON: {{"reply": "..."}}

Intentions, strongest first:
{intentions}"""

MOTOR_SCHEMA = {
    "type": "object",
    "properties": {"reply": {"type": "string"}},
    "required": ["reply"],
}


MOTOR_CHOICE_PROMPT = """You are a voice. You put a mind's intentions into words. You do not think for yourself: express only what the intentions say, strongest first, and add no reasoning of your own.

Reply format: {action_format}
You may only choose from: {allowed}. These are the only ones the intentions mention. If they are fewer than you need, fill the rest with "undecided".
Reply as JSON: {{"choices": [...], "reason": "..."}}

Intentions, strongest first:
{intentions}"""


def motor_choice_schema(allowed: list[str], n: int) -> dict:
    """The motor can only name options the mind's intentions mention, or "undecided".
    Enforced by constrained decoding, since a small model ignores the rule in prose."""
    return {
        "type": "object",
        "properties": {
            "choices": {"type": "array", "minItems": n, "maxItems": n,
                        "items": {"type": "string", "enum": allowed + ["undecided"]}},
            "reason": {"type": "string"},
        },
        "required": ["choices", "reason"],
    }


def neuron_schema(max_out: int) -> dict:
    """NEURON_SCHEMA with a cap on how many thoughts one firing may write."""
    schema = json.loads(json.dumps(NEURON_SCHEMA))
    schema["properties"]["thoughts"]["maxItems"] = max_out
    return schema


def numbered(texts: list[str]) -> str:
    return "\n".join(f"{i + 1}. {t}" for i, t in enumerate(texts))
