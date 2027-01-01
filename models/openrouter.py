"""Adapter for OpenRouter (https://openrouter.ai), one API that gives access to many models.

It speaks the same "Chat Completions" format as OpenAI. The audio is sent as an `input_audio`
part (base64-encoded WAV).

The OPENROUTER_API_KEY environment variable is required. The key is only ever put in the
Authorization header; it is never printed or saved to the results.

Temporary failures (rate limits, server errors, network errors) are retried with a growing pause.
Usage, cost, provider name and reasoning text (if any) are kept in response_meta.
"""
from __future__ import annotations

import base64
import os
import time

import httpx

from .base import Adapter, AdapterResult, Item

BASE_URL = "https://openrouter.ai/api/v1"
# HTTP status codes that mean "try again later" (rate limit, timeout, server overloaded...).
RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 520, 522, 524, 529}


class MissingOpenRouterKey(RuntimeError):
    """Raised when OPENROUTER_API_KEY is not set, so the CLI can print a clear message."""


class OpenRouterAdapter(Adapter):
    name = "openrouter"
    reports_cost = True
    base_url = BASE_URL
    key_env = "OPENROUTER_API_KEY"  # None = the server needs no key (see models/local.py)

    def __init__(self, model: str, temperature: float | None = 0.0, max_tokens: int = 16000,
                 reasoning_effort: str | None = None, reasoning_max_tokens: int | None = None,
                 timeout_s: float = 300.0, max_attempts: int = 5,
                 transport: httpx.BaseTransport | None = None):
        """`transport` exists only so tests can plug in a fake network; leave it as None normally."""
        if self.key_env and not os.environ.get(self.key_env):
            raise MissingOpenRouterKey(f"{self.key_env} is not set. Export it and re-run.")
        if not model:
            raise ValueError(f"--model-id is required for {self.name} (e.g. google/gemini-3.8-flash, gemma4:e4b)")
        self.model = model
        self.temperature = temperature  # None = do not send a temperature at all
        self.max_tokens = max_tokens
        self.reasoning_effort = reasoning_effort
        self.reasoning_max_tokens = reasoning_max_tokens
        self.max_attempts = max_attempts
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout_s, transport=transport)

    def describe(self) -> dict:
        return {"adapter": self.name, "model": self.model, "temperature": self.temperature,
                "max_tokens": self.max_tokens, "reasoning_effort": self.reasoning_effort,
                "reasoning_max_tokens": self.reasoning_max_tokens, "base_url": self.base_url}

    def _headers(self) -> dict:
        if not self.key_env:
            return {}
        # Read the key at request time, so it never has to be stored on the object.
        return {"Authorization": f"Bearer {os.environ[self.key_env]}",
                "HTTP-Referer": "https://localhost/progdrumbench", "X-Title": "ProgDrumBench"}

    def build_body(self, item: Item) -> dict:
        """The JSON body of the request: model settings + the prompt + the audio."""
        audio_b64 = base64.b64encode(item.wav_path.read_bytes()).decode()
        body = {"model": self.model, "max_tokens": self.max_tokens, "usage": {"include": True},
                "messages": [{"role": "user", "content": [
                    {"type": "text", "text": item.prompt},
                    {"type": "input_audio", "input_audio": {"data": audio_b64, "format": "wav"}}]}]}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        if self.reasoning_max_tokens:  # some models (e.g. gemini-2.5-pro) ignore "effort" and need a token budget
            body["reasoning"] = {"max_tokens": self.reasoning_max_tokens}
        elif self.reasoning_effort:
            body["reasoning"] = {"effort": self.reasoning_effort}
        return body

    def _post_with_retries(self, body: dict) -> tuple[dict, list[dict]]:
        """Send the request, retrying temporary failures.

        Returns (reply JSON, log of every attempt). Raises RuntimeError when the request fails for
        good: a non-retryable error, or still failing after `max_attempts` tries.
        """
        attempts = []
        last_error = None
        for attempt in range(1, self.max_attempts + 1):
            started = time.time()
            try:
                response = self._client.post("/chat/completions", json=body, headers=self._headers())
                status = response.status_code
                is_json = response.headers.get("content-type", "").startswith("application/json")
                data = response.json() if is_json else None
            except (httpx.TransportError, ValueError) as error:  # network problem or unreadable JSON
                status, data = None, None
                last_error = f"{type(error).__name__}: {error}"

            # OpenRouter can answer "200 OK" and still carry an "error" object (the upstream model failed).
            error_object = data.get("error") if isinstance(data, dict) else None
            error_code = error_object.get("code") if error_object else None
            attempts.append({"attempt": attempt, "http_status": status, "error_code": error_code,
                             "latency_s": round(time.time() - started, 3)})

            if status == 200 and data and not error_object and data.get("choices"):
                return data, attempts

            if status is not None:  # we got a reply, but it is not usable
                last_error = f"HTTP {status}: {str(error_object or (data or response.text[:300]))[:500]}"
            retryable = (status is None or status in RETRY_STATUS
                         or (isinstance(error_code, int) and error_code in RETRY_STATUS))
            if not retryable or attempt == self.max_attempts:
                raise RuntimeError(f"{self.name} request failed after {attempt} attempt(s): {last_error}")
            time.sleep(min(60, 2 ** attempt))  # wait 2, 4, 8, 16... seconds (at most 60)
        raise RuntimeError("max_attempts must be at least 1")

    def predict(self, item: Item) -> AdapterResult:
        body = self.build_body(item)
        started = time.time()
        data, attempts = self._post_with_retries(body)

        choice = data["choices"][0]
        message = choice.get("message") or {}
        content = message.get("content")
        if isinstance(content, list):  # some providers return the text in several parts; join them
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        usage = data.get("usage") or {}

        # Save the request settings, but not the (huge) audio payload.
        request = {key: value for key, value in body.items() if key != "messages"}
        request |= {"messages": "[text prompt + input_audio wav base64 omitted]",
                    "audio_sha256": item.wav_sha256, "endpoint": f"{self.base_url}/chat/completions"}
        return AdapterResult(
            raw_response=content or "",
            model_id=self.model,
            model_version=data.get("model"),
            request=request,
            response_meta={
                "response_id": data.get("id"),
                "created": data.get("created"),
                "provider": data.get("provider"),
                "system_fingerprint": data.get("system_fingerprint"),
                "finish_reason": choice.get("finish_reason"),
                "native_finish_reason": choice.get("native_finish_reason"),
                "usage": usage,
                "cost_usd": usage.get("cost"),
                "attempts": attempts,
                "latency_s": round(time.time() - started, 3),
                "reasoning": message.get("reasoning"),
            })
