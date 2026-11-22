"""Adapter for OpenAI's audio-capable chat models (Chat Completions API with an `input_audio` part).

Needs the OPENAI_API_KEY environment variable. The model defaults to $OPENAI_AUDIO_MODEL, or
gpt-audio-1.5 if that is not set.

We do not ask OpenAI to enforce a JSON format ("Structured Outputs"), because not every audio model
supports it; the reply is parsed by `benchmark.normalize` instead. One request per item, and no
second "please fix your answer" request (v0).
"""
from __future__ import annotations

import base64
import os
import time

from .base import Adapter, AdapterResult, Item

DEFAULT_MODEL = "gpt-audio-1.5"


class MissingAPIKey(RuntimeError):
    """Raised when OPENAI_API_KEY is not set, so the CLI can print a clear message."""


class OpenAIAudioAdapter(Adapter):
    name = "openai"

    def __init__(self, model: str | None = None, temperature: float | None = 0.0, max_tokens: int = 8192,
                 timeout_s: float = 180.0):
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise MissingAPIKey(
                "OPENAI_API_KEY is not set. Export it (export OPENAI_API_KEY=sk-...) and re-run; "
                "the 'constant', 'onset' and 'oracle' adapters work without a key.")
        # Imported here, not at the top, so the baselines work without the openai package configured.
        from openai import OpenAI

        self.client = OpenAI(api_key=key, timeout=timeout_s, max_retries=2)
        self.model = model or os.environ.get("OPENAI_AUDIO_MODEL", DEFAULT_MODEL)
        self.temperature = temperature  # None = do not send a temperature at all
        self.max_tokens = max_tokens

    def describe(self) -> dict:
        return {"adapter": self.name, "model": self.model, "temperature": self.temperature,
                "max_tokens": self.max_tokens}

    def predict(self, item: Item) -> AdapterResult:
        # The API takes audio as text, so the WAV bytes are base64-encoded.
        audio_b64 = base64.b64encode(item.wav_path.read_bytes()).decode()
        params = {"model": self.model, "modalities": ["text"], "store": False,
                  "max_completion_tokens": self.max_tokens}
        if self.temperature is not None:
            params["temperature"] = self.temperature
        messages = [{"role": "user", "content": [
            {"type": "text", "text": item.prompt},
            {"type": "input_audio", "input_audio": {"data": audio_b64, "format": "wav"}},
        ]}]

        started = time.time()
        response = self.client.chat.completions.create(messages=messages, **params)
        latency_s = time.time() - started

        message = response.choices[0].message
        # Normally the answer is in `content`; some audio models put it in an audio transcript instead.
        # `getattr(x, "name", None)` reads x.name but gives None when the attribute does not exist.
        transcript = getattr(getattr(message, "audio", None), "transcript", None)
        text = message.content or transcript or ""
        usage = response.usage.model_dump() if getattr(response, "usage", None) else None

        return AdapterResult(
            raw_response=text,
            model_id=self.model,
            model_version=response.model,
            # Save the request settings, but not the (huge) audio payload.
            request={**params, "messages": "[text prompt + input_audio wav base64 omitted]",
                     "audio_sha256": item.wav_sha256},
            response_meta={
                "response_id": response.id,
                "created": response.created,
                "system_fingerprint": getattr(response, "system_fingerprint", None),
                "finish_reason": response.choices[0].finish_reason,
                "usage": usage,
                "latency_s": round(latency_s, 3),
            })
