"""Remove API keys from error text before it is printed or saved in a results folder.

Our own code never writes a key, but an error raised by a library or sent back by a provider can quote
the request, and results folders are committed and published.
"""
from __future__ import annotations

import os
import re

KEY_ENV_VARS = ("OPENAI_API_KEY", "OPENROUTER_API_KEY")
# Anything shaped like an OpenAI or OpenRouter key. Also catches a key that was cut short by truncation.
_KEY_SHAPE = re.compile(r"\bsk-[A-Za-z0-9_*-]{8,}")


def redact(text: str) -> str:
    """`text` with every configured API key, and anything that looks like one, replaced by [REDACTED]."""
    for name in KEY_ENV_VARS:
        key = os.environ.get(name, "").strip()
        if len(key) >= 8:  # a very short placeholder value could match ordinary words
            text = text.replace(key, "[REDACTED]")
    return _KEY_SHAPE.sub("[REDACTED]", text)
