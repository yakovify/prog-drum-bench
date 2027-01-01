"""The adapter interface: what every "model" in this benchmark must look like.

An *adapter* is a small class that takes one benchmark item (an audio file plus the prompt) and
returns the model's answer as raw text. Real AI models (OpenAI, OpenRouter) and simple baselines
(constant, onset, ...) are all adapters, so the rest of the code never needs to know which is which.

Every adapter returns *raw text* (normally a JSON string). The runner then cleans it up with
`benchmark.normalize`, so baselines and real models go through exactly the same parsing path.

Python note: `@dataclass` generates the constructor for you. `Item("p01", "full_mix", ...)` fills
the fields below in the order they are listed.
"""
from __future__ import annotations  # lets us write modern type hints such as `str | None`

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Item:
    """One question of the benchmark: one audio file to analyse."""
    passage_id: str    # e.g. "p05_78_223"
    condition: str     # "isolated_drums" (drums only) or "full_mix" (drums + band)
    difficulty: str    # label from the dataset, used to group results
    wav_path: Path     # the audio file the model listens to
    wav_sha256: str    # fingerprint of that file, saved with the results for reproducibility
    duration_s: float  # clip length in seconds
    prompt: str        # the instruction text sent with the audio


@dataclass
class AdapterResult:
    """What an adapter returns for one item."""
    raw_response: str              # the model's answer, exactly as received
    model_id: str                  # the model (or adapter) that was asked for
    model_version: str | None      # the exact version the provider says it used, if known
    # `field(default_factory=dict)` means "a fresh empty dict for every result".
    request: dict = field(default_factory=dict)        # request settings (without the audio bytes)
    response_meta: dict = field(default_factory=dict)  # usage, cost, response id, latency...


class Adapter:
    """Base class. A new adapter subclasses this and implements `predict`."""
    name = "base"
    # False for adapters that are not real contestants (the oracle, which just returns the answers).
    is_model = True
    # A run with a cost limit (--max-cost) is refused unless one of these is True, because the limit could
    # never stop it. `reports_cost` means that `response_meta["cost_usd"]` says what each call cost.
    free = False
    reports_cost = False

    def describe(self) -> dict:
        """Settings of this adapter, saved in run.json so a run can be reproduced."""
        return {"adapter": self.name}

    def predict(self, item: Item) -> AdapterResult:
        """Analyse one item and return the raw answer. Subclasses must override this."""
        raise NotImplementedError
