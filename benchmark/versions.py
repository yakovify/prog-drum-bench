"""Benchmark versions: which prompt is sent, and which conditions are run.

Scores are only comparable between runs of the same version, so every run records its version
(`bench_version` in run.json) and `benchmark.repeats` never averages runs of different versions.

To change the prompt or the set of conditions, ADD a new entry here; never edit an existing one,
since old results were recorded against it. Grader changes are versioned separately
(graders/config.py) because `grade <run_dir>` can rescore old runs, while a prompt or condition
change needs new model calls.

Run a version with `python -m benchmark.cli run --model ... --bench-version <key>`.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .generate import CONDITIONS
from .prompt import PROMPT, PROMPT_ID


@dataclass(frozen=True)  # frozen: a version cannot be changed after it is created
class Version:
    prompt_id: str
    prompt: str                   # the exact text sent with every item
    conditions: tuple[str, ...]   # keys of manifest.json "conditions" that this version runs

    @property
    def prompt_sha256(self) -> str:
        return hashlib.sha256(self.prompt.encode()).hexdigest()


VERSIONS = {
    "v0": Version(PROMPT_ID, PROMPT, CONDITIONS),
}
DEFAULT_VERSION = "v0"  # also assumed for runs recorded before versions existed
