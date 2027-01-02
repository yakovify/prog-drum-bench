"""Adapter for a model running on this computer behind an OpenAI-compatible server.

Works with Ollama (default address, http://localhost:11434/v1) and llama.cpp's llama-server
(http://localhost:8080/v1, pass it with --base-url). It sends exactly the same request as the
OpenRouter adapter (prompt + base64 WAV as `input_audio`), but without an API key, so the cost is 0.
"""
from __future__ import annotations

from .openrouter import OpenRouterAdapter

DEFAULT_BASE_URL = "http://localhost:11434/v1"  # Ollama


class LocalAdapter(OpenRouterAdapter):
    name = "local"
    free = True
    key_env = None  # local servers need no key

    def __init__(self, model: str, base_url: str | None = None, timeout_s: float = 900.0,
                 max_attempts: int = 2, **options):
        """Local models are slower (longer timeout); failures are rarely rate limits, so retry less."""
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")  # must be set before the client opens
        super().__init__(model, timeout_s=timeout_s, max_attempts=max_attempts, **options)
