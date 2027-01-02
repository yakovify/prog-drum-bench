"""Isolated agent-harness staging, anti-leakage auditing, and prediction demapping.

Track 2 of ProgDrumBench evaluates coding agents (Codex, Antigravity, Claude Code) on blind
MIR/DSP engineering: given only the 20 raw WAVs, the frozen prompt, the output JSON schema,
and a Python/shell environment with no access to the repo or network, produce valid JSON
transcriptions for every clip.

Because the repository is public and passage IDs encode ground-truth answers (e.g.
`p04_78_322`, `p06_alt_78_44`), `export_bundle` defaults to blind shuffled filenames
(`audio/clip_01.wav` .. `audio/clip_20.wav`), scrubs benchmark identifiers from the exported
schema, writes the private mapping strictly outside the bundle, and runs `audit_bundle`
automatically to verify zero leakage.
"""
from __future__ import annotations

import copy
import hashlib
import json
import random
import shutil
from pathlib import Path

from .generate import sha256_file
from .paths import DATASET_DIR, MANIFEST_PATH, SCHEMA_DIR
from .safe_read import UnsafeFile, check_regular_file, read_bytes
from .versions import DEFAULT_VERSION, VERSIONS

DEFAULT_SEED = 20261224
VALID_MODALITIES = ("pure_dsp", "audio_plus_dsp")

FORBIDDEN_DIRS = {".git", "benchmark", "graders", "results", "dataset", "tests", "models"}
FORBIDDEN_FILES = {
    "manifest.json", "SPEC.md", "README.md", "AGENTS.md", "CLAUDE.md", "CONTRIBUTING.md", "mapping.json",
}
FORBIDDEN_EXTENSIONS = {".mid", ".midi"}
STATIC_FORBIDDEN_TOKENS = (
    "progdrumbench",
    "prog-drum-bench",
    "yakovify",
    "gt.json",
    "passages.py",
    "fluidr3_gm",
    "mapping.json",
    "isolated_drums",
    "full_mix",
)


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def neutralize_schema(schema: dict) -> dict:
    """Return a copy of model_output.schema.json with benchmark identifiers removed.

    All validation constraints (required keys, types, patterns, enums, additionalProperties)
    remain identical.
    """
    clean = copy.deepcopy(schema)
    clean["$id"] = "https://example.local/schema/drum_transcription.v0.json"
    clean["title"] = "Drum transcription output"
    props = clean.get("properties")
    if isinstance(props, dict):
        props.pop("schema_version", None)
    return clean


def build_task_md(modality: str = "pure_dsp", has_venv: bool = False) -> str:
    """Return neutral, zero-leakage instructions placed in `<bundle>/TASK.md`."""
    if modality not in VALID_MODALITIES:
        raise ValueError(f"unknown modality {modality!r} ({'|'.join(VALID_MODALITIES)})")

    if modality == "pure_dsp":
        modality_rule = (
            "- **Analysis method (pure DSP / code only):** Analyze every WAV file strictly using "
            "code and signal-processing libraries (Python `numpy`, `scipy`, `librosa`, `soundfile`, "
            "`ffmpeg`, etc.). Do **not** attach or open `.wav` files with native multimodal audio-"
            "reading tools."
        )
    else:
        modality_rule = (
            "- **Analysis method (native audio + DSP):** You may combine native audio listening "
            "tools (if available in your environment) with Python signal-processing code "
            "(`numpy`, `scipy`, `librosa`, `soundfile`, `ffmpeg`, etc.) to maximize accuracy."
        )

    venv_note = (
        "\n- A clean Python virtual environment is pre-installed at `./.venv/bin/python` with "
        "`numpy`, `scipy`, `librosa`, `soundfile`, and `jsonschema`.\n"
        if has_venv
        else ""
    )

    return f"""# Drum Transcription Task

Analyze every `.wav` file in `audio/` and write one JSON transcription per clip into `predictions/`.

## Files in this workspace

- `audio/*.wav` — short original drum audio clips (either isolated drums or drums with accompaniment).
- `PROMPT.txt` — the exact musical specification (tempo, bars/time signatures/groupings, drum hit classes).
- `model_output.schema.json` — the strict JSON Schema every output file must validate against.
- `predictions/` — output directory where you must write one `<stem>.json` for each `audio/<stem>.wav`
  (for example, `audio/clip_01.wav` -> `predictions/clip_01.json`).{venv_note}

## Rules

1. **Follow `PROMPT.txt` and `model_output.schema.json` strictly.**
   - `tempo_bpm` is **quarter-note** BPM, constant for the whole clip.
   - `bars` lists bar starts in seconds with `time_signature` (e.g. `"4/4"`, `"7/8"`, `"15/16"`) and
     pulse `grouping` (array of integers summing to the numerator, or `null`).
   - `events` lists drum hits `{{"time": <seconds>, "instrument": "kick"|"snare"|"hihat"|"cymbal"|"tom"}}`.
   - Validate every output file against `model_output.schema.json` before finishing.
2. **Process every clip independently.** Do not copy transcriptions between clips or match clips against each other.
3. {modality_rule[2:]}
4. **Stay strictly inside this directory.** Do not read files outside this workspace and do not use
   network access or web search.
5. **Deliver all predictions.** When finished, `predictions/` must contain one valid `.json` file for
   every `.wav` file in `audio/`.
"""


def _dataset_items(version: str = DEFAULT_VERSION) -> list[dict]:
    bench = VERSIONS[version]
    manifest = json.loads(MANIFEST_PATH.read_text())
    items = []
    for entry in manifest["passages"]:
        for condition in bench.conditions:
            cond_info = entry["conditions"][condition]
            wav = DATASET_DIR / cond_info["wav"]
            if not wav.exists():
                raise FileNotFoundError(f"missing dataset WAV: {wav}")
            items.append({
                "passage_id": entry["passage_id"],
                "condition": condition,
                "difficulty": entry["difficulty"],
                "duration_s": entry["duration_s"],
                "wav": wav,
                "wav_sha256": cond_info.get("wav_sha256") or sha256_file(wav),
            })
    return items


def export_bundle(
    out_dir: Path,
    mapping_out: Path,
    *,
    seed: int = DEFAULT_SEED,
    blind: bool = True,
    modality: str = "pure_dsp",
    version: str = DEFAULT_VERSION,
    force: bool = False,
    has_venv: bool = False,
) -> dict:
    """Export an isolated staging bundle and write its private mapping strictly outside `out_dir`."""
    if modality not in VALID_MODALITIES:
        raise ValueError(f"unknown modality {modality!r} ({'|'.join(VALID_MODALITIES)})")
    out_dir = Path(out_dir).resolve()
    mapping_out = Path(mapping_out).resolve()

    if _is_within(mapping_out, out_dir):
        raise ValueError(f"mapping_out ({mapping_out}) must be strictly outside bundle dir ({out_dir})")

    if out_dir.exists():
        if not force and any(out_dir.iterdir()):
            raise FileExistsError(f"bundle dir already exists and is non-empty: {out_dir} (pass force=True)")
        shutil.rmtree(out_dir)

    audio_dir = out_dir / "audio"
    pred_dir = out_dir / "predictions"
    audio_dir.mkdir(parents=True, exist_ok=True)
    pred_dir.mkdir(parents=True, exist_ok=True)

    bench = VERSIONS[version]
    items = _dataset_items(version)
    if blind:
        rng = random.Random(seed)
        rng.shuffle(items)

    bundle_clips: list[dict] = []
    mapping_clips: list[dict] = []
    hash_acc = hashlib.sha256()

    for idx, item in enumerate(items, 1):
        stem = f"clip_{idx:02d}" if blind else f"{item['passage_id']}__{item['condition']}"
        dest = audio_dir / f"{stem}.wav"
        shutil.copy2(item["wav"], dest)
        copied_sha = sha256_file(dest)
        if copied_sha != item["wav_sha256"]:
            raise RuntimeError(f"WAV sha256 mismatch for {dest}: {copied_sha} != {item['wav_sha256']}")

        bundle_clips.append({
            "clip": stem,
            "file": f"audio/{stem}.wav",
            "duration_s": item["duration_s"],
            "sha256": copied_sha,
        })
        mapping_clips.append({
            "clip": stem,
            "file": f"audio/{stem}.wav",
            "passage_id": item["passage_id"],
            "condition": item["condition"],
            "difficulty": item["difficulty"],
            "wav_sha256": copied_sha,
        })
        hash_acc.update(f"{stem}:{copied_sha}\n".encode())

    (out_dir / "PROMPT.txt").write_text(bench.prompt)
    hash_acc.update(bench.prompt.encode())

    raw_schema = json.loads((SCHEMA_DIR / "model_output.schema.json").read_text())
    exported_schema = neutralize_schema(raw_schema) if blind else raw_schema
    schema_text = json.dumps(exported_schema, indent=2) + "\n"
    (out_dir / "model_output.schema.json").write_text(schema_text)
    hash_acc.update(schema_text.encode())

    task_md = build_task_md(modality=modality, has_venv=has_venv)
    (out_dir / "TASK.md").write_text(task_md)
    hash_acc.update(task_md.encode())

    bundle_sha256 = hash_acc.hexdigest()
    bundle_manifest = {
        "blind": blind,
        "modality": modality,
        "n_clips": len(bundle_clips),
        "prompt_sha256": bench.prompt_sha256,
        "bundle_sha256": bundle_sha256,
        "clips": bundle_clips,
    }
    (out_dir / "bundle_manifest.json").write_text(json.dumps(bundle_manifest, indent=2) + "\n")

    mapping = {
        "schema_version": "progdrumbench.harness_mapping.v1",
        "bundle_dir": str(out_dir),
        "bundle_sha256": bundle_sha256,
        "bench_version": version,
        "prompt_id": bench.prompt_id,
        "prompt_sha256": bench.prompt_sha256,
        "blind": blind,
        "seed": seed if blind else None,
        "modality": modality,
        "clips": mapping_clips,
    }
    mapping_out.parent.mkdir(parents=True, exist_ok=True)
    mapping_out.write_text(json.dumps(mapping, indent=2) + "\n")

    violations = audit_bundle(out_dir, blind=blind, version=version, allow_predictions=False)
    if violations:
        raise RuntimeError("bundle failed anti-leakage audit:\n- " + "\n- ".join(violations))
    return mapping


def _passage_ids() -> list[str]:
    manifest = json.loads(MANIFEST_PATH.read_text())
    return [entry["passage_id"] for entry in manifest["passages"]]


def _expected_wav_hashes(version: str = DEFAULT_VERSION) -> set[str]:
    return {item["wav_sha256"] for item in _dataset_items(version)}


def audit_bundle(
    bundle_dir: Path,
    *,
    blind: bool = True,
    version: str = DEFAULT_VERSION,
    allow_predictions: bool = False,
) -> list[str]:
    """Verify an exported harness bundle has zero ground-truth or repo leakage.

    Returns a list of human-readable violation strings (empty list = PASS).
    """
    bundle_dir = Path(bundle_dir).resolve()
    violations: list[str] = []
    if not bundle_dir.is_dir():
        return [f"bundle dir does not exist: {bundle_dir}"]

    bench = VERSIONS[version]
    expected_hashes = _expected_wav_hashes(version)
    forbidden_tokens = [tok.lower() for tok in STATIC_FORBIDDEN_TOKENS]
    if blind:
        forbidden_tokens.extend(pid.lower() for pid in _passage_ids())

    # 1. Check required files exist and match frozen prompt
    prompt_path = bundle_dir / "PROMPT.txt"
    if not prompt_path.exists():
        violations.append("missing PROMPT.txt")
    else:
        prompt_sha = hashlib.sha256(prompt_path.read_text().encode()).hexdigest()
        if prompt_sha != bench.prompt_sha256:
            violations.append(f"PROMPT.txt sha256 mismatch: {prompt_sha} != {bench.prompt_sha256}")

    schema_path = bundle_dir / "model_output.schema.json"
    if not schema_path.exists():
        violations.append("missing model_output.schema.json")

    pred_dir = bundle_dir / "predictions"
    if not pred_dir.is_dir():
        violations.append("missing predictions/ directory")
    elif not allow_predictions and any(pred_dir.iterdir()):
        violations.append("predictions/ directory is not empty before run")

    # 2. Check audio/ inventory and sha256 pins
    audio_dir = bundle_dir / "audio"
    if not audio_dir.is_dir():
        violations.append("missing audio/ directory")
    else:
        wavs = sorted(audio_dir.glob("*.wav"))
        other_audio = [p.name for p in audio_dir.iterdir() if p.suffix.lower() != ".wav"]
        if other_audio:
            violations.append(f"unexpected non-WAV files in audio/: {other_audio}")
        if len(wavs) != len(expected_hashes):
            violations.append(f"expected {len(expected_hashes)} WAVs in audio/, found {len(wavs)}")
        found_hashes = {sha256_file(w) for w in wavs}
        if found_hashes != expected_hashes:
            violations.append("WAV sha256 set in audio/ does not match pinned dataset manifest")

    # 3. Walk workspace (skipping .venv site-packages, while checking .venv has no repo pkgs)
    venv_dir = bundle_dir / ".venv"
    if venv_dir.is_dir():
        for sp in venv_dir.rglob("site-packages"):
            for forbidden_pkg in ("benchmark", "graders", "progdrumbench"):
                if (sp / forbidden_pkg).exists():
                    violations.append(f"repo package leaked into bundle .venv: {sp / forbidden_pkg}")

    for path in sorted(bundle_dir.rglob("*")):
        rel = path.relative_to(bundle_dir)
        parts = rel.parts
        if parts[0] == ".venv":
            continue
        if path.is_symlink():
            violations.append(f"symbolic link present: {rel}")
            continue
        if parts[0] == "predictions" and allow_predictions:
            continue

        name_lower = path.name.lower()
        if path.is_dir() and path.name in FORBIDDEN_DIRS:
            violations.append(f"forbidden directory present: {rel}")
            continue
        if path.is_file():
            if path.name in FORBIDDEN_FILES or ("gt" in name_lower and path.suffix.lower() == ".json"):
                violations.append(f"forbidden file present: {rel}")
            if path.suffix.lower() in FORBIDDEN_EXTENSIONS:
                violations.append(f"forbidden MIDI file present: {rel}")

        rel_lower = str(rel).lower()
        for tok in forbidden_tokens:
            if tok in rel_lower:
                violations.append(f"forbidden token {tok!r} in path: {rel}")

        # Scan non-binary text files for leakage tokens
        if path.is_file() and path.suffix.lower() != ".wav":
            try:
                content_lower = path.read_text(encoding="utf-8").lower()
            except UnicodeDecodeError:
                continue
            for tok in forbidden_tokens:
                if tok in content_lower:
                    violations.append(f"forbidden token {tok!r} in file content: {rel}")

    return violations


def import_predictions(
    predictions_dir: Path,
    mapping_path: Path,
    out_dir: Path,
    *,
    meta: dict | None = None,
) -> dict:
    """Demap blind `<clip>.json` predictions into `<passage_id>__<condition>.json` for `--model file`.

    The agent could write in `predictions_dir`, so a symbolic link there is refused (UnsafeFile) before anything
    is copied: following it would copy a file from outside the agent's sandbox into the results.
    """
    if Path(predictions_dir).is_symlink():
        raise UnsafeFile(f"{predictions_dir} is a symbolic link, which is not allowed here")
    predictions_dir = Path(predictions_dir).resolve()
    mapping = json.loads(Path(mapping_path).read_text())
    for clip in mapping["clips"]:
        check_regular_file(predictions_dir / f"{clip['clip']}.json")
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    present = 0
    missing: list[str] = []
    for clip in mapping["clips"]:
        src = predictions_dir / f"{clip['clip']}.json"
        dest_name = f"{clip['passage_id']}__{clip['condition']}.json"
        dest = out_dir / dest_name
        if src.exists():
            dest.write_bytes(read_bytes(src))
            present += 1
        else:
            missing.append(f"{clip['clip']} ({dest_name})")

    expected = len(mapping["clips"])
    coverage = {"present": present, "expected": expected, "missing": missing}

    if meta is not None:
        full_meta = {
            "track": "agent_harness",
            **meta,
            "bundle_sha256": mapping.get("bundle_sha256"),
            "bench_version": mapping.get("bench_version", DEFAULT_VERSION),
            "prompt_id": mapping.get("prompt_id"),
            "prompt_sha256": mapping.get("prompt_sha256"),
            "coverage": coverage,
        }
        isolation = dict(full_meta.get("isolation") or {})
        isolation.setdefault("blind_filenames", bool(mapping.get("blind", True)))
        full_meta["isolation"] = isolation
        (out_dir / "harness_meta.json").write_text(json.dumps(full_meta, indent=2) + "\n")

    return {"out_dir": str(out_dir), "coverage": coverage}
