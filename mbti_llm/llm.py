"""LLM backends.

Every call goes through `LLM.json_call(prompt, schema, temperature, seed)`,
which returns parsed JSON. At P = 0 neurons run at temperature 0 and are
deterministic; all randomness comes from the personality dials (P's
noradrenaline, I's wiring seed), with seeds so runs can be repeated.

Calls are cached on disk keyed by (model, prompt, schema), so identical inputs
across personality configs are computed only once.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path


class LLM:
    name = "base"

    def __init__(self, cache_path: Path | None = None):
        self.calls = 0          # calls actually sent to the model
        self.cache_hits = 0
        self.seconds = 0.0
        self._db = None
        self._lock = threading.Lock()
        if cache_path is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(str(cache_path), check_same_thread=False)
            self._db.execute("CREATE TABLE IF NOT EXISTS cache (k TEXT PRIMARY KEY, v TEXT)")

    def _key(self, prompt: str, schema: dict, temperature: float, seed: int, max_tokens: int | None = None) -> str:
        sample = [round(temperature, 4), seed] if temperature > 0 else []
        extra = [max_tokens] if max_tokens else []
        raw = json.dumps([self.name, prompt, schema, *sample, *extra], sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()

    def json_call(self, prompt: str, schema: dict, temperature: float = 0.0, seed: int = 0,
                  max_tokens: int | None = None) -> dict:
        key = self._key(prompt, schema, temperature, seed, max_tokens)
        if self._db is not None:
            with self._lock:
                row = self._db.execute("SELECT v FROM cache WHERE k=?", (key,)).fetchone()
            if row:
                self.cache_hits += 1
                return json.loads(row[0])
        start = time.time()
        result = self._generate(prompt, schema, temperature, seed, max_tokens)
        self.seconds += time.time() - start
        self.calls += 1
        if self._db is not None:
            with self._lock:
                self._db.execute("INSERT OR REPLACE INTO cache VALUES (?, ?)", (key, json.dumps(result)))
                self._db.commit()
        return result

    def _generate(self, prompt: str, schema: dict, temperature: float, seed: int,
                  max_tokens: int | None = None) -> dict:
        raise NotImplementedError

    def text_call(self, prompt: str, temperature: float = 0.0, seed: int = 0, max_tokens: int = 200) -> str:
        """Free text, no JSON grammar (much faster on a small model). Cached like json_call."""
        out = self.json_call(prompt, {"text": True, "max_tokens": max_tokens}, temperature, seed)
        return out.get("text", "")


class LlamaCppLLM(LLM):
    """A local GGUF model (e.g. Gemma 3) through llama-cpp-python, CPU-friendly."""

    def __init__(self, model_path: str, n_ctx: int = 8192, n_threads: int | None = None,
                 max_tokens: int = 1024, cache_path: Path | None = None):
        super().__init__(cache_path)
        from llama_cpp import Llama  # imported lazily so tests don't need it

        self.name = Path(model_path).name
        self.max_tokens = max_tokens
        self.model = Llama(model_path=model_path, n_ctx=n_ctx, n_threads=n_threads,
                           seed=0, verbose=False)

    def _generate(self, prompt: str, schema: dict, temperature: float, seed: int,
                  max_tokens: int | None = None) -> dict:
        if schema.get("text"):
            out = self.model.create_chat_completion(
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature, seed=seed, max_tokens=schema["max_tokens"])
            return {"text": out["choices"][0]["message"]["content"]}
        out = self.model.create_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object", "schema": schema},
            temperature=temperature,
            seed=seed,
            max_tokens=max_tokens or self.max_tokens,
        )
        text = out["choices"][0]["message"]["content"]
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {}


class EchoLLM(LLM):
    """Offline stand-in for tests: neurons pass every input through unchanged,
    sensors turn each line into a thought, motor joins the top thoughts."""

    name = "echo"

    def _generate(self, prompt: str, schema: dict, temperature: float, seed: int,
                  max_tokens: int | None = None) -> dict:
        props = schema.get("properties", {})
        if schema.get("text"):
            tail = prompt.rsplit("Inputs:", 1)[-1]
            lines = [l for l in tail.splitlines() if l[:1].isdigit() and ". " in l]
            return {"text": "\n".join(f"{l.split('. ', 1)[1]} [{l.split('.', 1)[0]}]" for l in lines)}
        tail = prompt.rsplit("Inputs:", 1)[-1] if "Inputs:" in prompt else prompt.rsplit("strongest first:", 1)[-1]
        lines = [l for l in tail.splitlines() if l[:1].isdigit() and ". " in l]
        if "choices" in props:
            allowed = [c for c in props["choices"]["items"]["enum"] if c != "undecided"]
            n = props["choices"]["minItems"]
            return {"choices": (allowed + ["undecided"] * n)[:n], "reason": lines[0].split(". ", 1)[1] if lines else ""}
        if "reply" in props:
            return {"reply": " / ".join(l.split(". ", 1)[1] for l in lines[:3])}
        if "observations" in props:
            body = prompt.split("TEXT:", 1)[-1].strip()
            parts = [p.strip() for p in body.replace("\n", " ").split(".") if p.strip()]
            return {"observations": [{"text": p, "salience": 5} for p in parts[:4]]}
        return {"thoughts": [
            {"text": l.split(". ", 1)[1], "from": [int(l.split(".", 1)[0])]} for l in lines
        ]}
