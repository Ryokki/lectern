"""OpenAI-compatible chat client with JSON output, retries and an on-disk cache."""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

from .config import LLMConfig


class LLMError(RuntimeError):
    pass


def _extract_json(text: str):
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
        end = max(text.rfind("}"), text.rfind("]"))
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1])
        raise


class LLM:
    def __init__(self, cfg: LLMConfig, cache_dir: Path | None = None):
        from openai import OpenAI

        if not cfg.api_key:
            raise LLMError(
                f"No API key: set ${cfg.api_key_env} (or LECTERN_LLM_API_KEY), see `lectern doctor`."
            )
        self.cfg = cfg
        self.client = OpenAI(api_key=cfg.api_key, base_url=cfg.base_url, timeout=300, max_retries=2)
        self.cache_dir = cache_dir
        self.calls = 0
        self.tokens_in = 0
        self.tokens_out = 0

    def _cache_path(self, key: str) -> Path | None:
        if self.cache_dir is None:
            return None
        return self.cache_dir / "llm" / f"{key}.json"

    def _thinking_args(self, thinking: str) -> dict:
        if thinking == "off":
            return {"extra_body": {"thinking": {"type": "disabled"}}}
        if thinking:
            return {"extra_body": {"thinking": {"type": "enabled"}}, "reasoning_effort": thinking}
        return {}

    def stream_text(self, messages: list[dict], *, model: str | None = None, thinking: str | None = "off",
                    temperature: float = 0.3):
        """Yield the reply as it is generated (not cached: used for the learner's own questions)."""
        try:
            stream = self.client.chat.completions.create(
                model=model or self.cfg.model, messages=messages, temperature=temperature, stream=True,
                **self._thinking_args(self.cfg.thinking if thinking is None else thinking))
            self.calls += 1
            for ev in stream:
                if ev.choices and ev.choices[0].delta.content:
                    yield ev.choices[0].delta.content
        except Exception as e:
            raise LLMError(f"LLM call failed: {e}") from e

    def chat_json(self, system: str, user: str, *, model: str | None = None, thinking: str | None = None,
                  temperature: float = 0.3, validate=None, attempts: int = 3):
        """Ask for a JSON object. `validate(obj)` may raise ValueError to trigger a retry."""
        model = model or self.cfg.model
        thinking = self.cfg.thinking if thinking is None else thinking
        extra = self._thinking_args(thinking)
        key = hashlib.sha256(json.dumps([model, thinking, system, user, temperature]).encode()).hexdigest()[:32]
        cache = self._cache_path(key)
        if cache and cache.exists():
            obj = json.loads(cache.read_text(encoding="utf-8"))
            try:
                if validate:
                    validate(obj)
                return obj
            except ValueError:
                cache.unlink()

        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        last_err: Exception | None = None
        for attempt in range(attempts):
            try:
                resp = self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    response_format={"type": "json_object"},
                    **extra,
                )
                self.calls += 1
                if resp.usage:
                    self.tokens_in += resp.usage.prompt_tokens or 0
                    self.tokens_out += resp.usage.completion_tokens or 0
                text = resp.choices[0].message.content or ""
                obj = _extract_json(text)
                if validate:
                    validate(obj)
                if cache:
                    cache.parent.mkdir(parents=True, exist_ok=True)
                    cache.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
                return obj
            except (ValueError, json.JSONDecodeError) as e:   # bad output: tell the model and retry
                last_err = e
                messages = messages[:2] + [
                    {"role": "assistant", "content": text if "text" in locals() else ""},
                    {"role": "user", "content": f"Your output was invalid: {e}. Return the corrected JSON only."},
                ]
            except Exception as e:  # network / API errors
                last_err = e
                time.sleep(2 * (attempt + 1))
        raise LLMError(f"LLM call failed after {attempts} attempts: {last_err}")
