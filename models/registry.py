"""Turn an adapter name from the command line (e.g. "onset") into an adapter object.

The imports sit inside the function on purpose: the OpenAI / OpenRouter adapters need extra
packages and an API key, and we do not want `--model constant` to fail because of them.
"""
from __future__ import annotations

from .base import Adapter

# Every name accepted by `--model`.
ADAPTERS = ("constant", "hihat_spam", "onset", "oracle", "file", "openai", "openrouter", "local")


def make_adapter(name: str, **options) -> Adapter:
    """Create the adapter called `name`.

    `options` are the optional command-line settings (model_id, temperature, pred_dir, ...).
    Each adapter picks the ones it understands and ignores the rest.
    Raises ValueError for an unknown name or a missing required option.
    """
    if name == "constant":
        from .baselines import ConstantAdapter
        return ConstantAdapter()
    if name == "hihat_spam":
        from .baselines import HihatSpamAdapter
        return HihatSpamAdapter()
    if name == "onset":
        from .baselines import OnsetBaseline
        return OnsetBaseline()
    if name == "oracle":
        from .baselines import OracleAdapter
        return OracleAdapter()
    if name == "file":
        from .baselines import FileAdapter
        if not options.get("pred_dir"):
            raise ValueError("--pred-dir is required for the file adapter")
        return FileAdapter(options["pred_dir"], options.get("label"), options.get("meta"))
    if name == "openai":
        from .openai_audio import OpenAIAudioAdapter
        return OpenAIAudioAdapter(model=options.get("model_id"), temperature=options.get("temperature", 0.0))
    if name == "openrouter":
        from .openrouter import OpenRouterAdapter
        return OpenRouterAdapter(
            model=options.get("model_id"),
            temperature=options.get("temperature", 0.0),
            max_tokens=options.get("max_tokens") or 16000,
            reasoning_effort=options.get("reasoning_effort"),
            reasoning_max_tokens=options.get("reasoning_max_tokens"),
        )
    if name == "local":
        from .local import LocalAdapter
        return LocalAdapter(
            model=options.get("model_id"),
            base_url=options.get("base_url"),
            temperature=options.get("temperature", 0.0),
            max_tokens=options.get("max_tokens") or 16000,
        )
    raise ValueError(f"unknown adapter {name!r} ({'|'.join(ADAPTERS)})")
