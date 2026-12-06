"""The three fixed prompts.

NEURON_PROMPT is shared, word for word, by every neuron in every personality.
SENSOR_PROMPT and MOTOR_PROMPT belong to the senses and motor layers, which
are also identical across personalities. None of them mention MBTI, dials,
weights, or where the cell sits in the network.
"""

NEURON_PROMPT = """You are one small part of a larger mind. You receive thoughts and produce the thoughts that follow from them.

Rules:
- Each output thought is one short line.
- Each output lists which input thoughts it comes from, by number.
- Merge inputs that mean the same thing into one thought.
- Combine inputs into a conclusion when one follows.
- Keep an input as-is when nothing combines with it.
- Every input must be used by at least one output.
- Do not add anything that does not follow from the inputs.

Example:
Inputs:
1. The road is wet
2. It rained this morning
3. Rain makes roads wet
4. The bakery opens at 8
Output:
{{"thoughts": [
  {{"text": "The road is wet from the morning rain", "from": [1, 2, 3]}},
  {{"text": "The bakery opens at 8", "from": [4]}}
]}}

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
                },
                "required": ["text", "from"],
            },
            "minItems": 1,
        }
    },
    "required": ["thoughts"],
}

SENSOR_PROMPT = """You are a sense organ. Read the text and list what you observe in it{focus}.

Rules:
- Each observation is one short line, stated plainly.
- Report only what the text says. Do not draw conclusions or give opinions.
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

Reply format: {action_format}
Reply as JSON: {{"reply": "..."}}

Intentions, strongest first:
{intentions}"""

MOTOR_SCHEMA = {
    "type": "object",
    "properties": {"reply": {"type": "string"}},
    "required": ["reply"],
}


def numbered(texts: list[str]) -> str:
    return "\n".join(f"{i + 1}. {t}" for i, t in enumerate(texts))
