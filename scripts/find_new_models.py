#!/usr/bin/env python3
"""List audio models that this benchmark could run and that have no results here yet.

    python3 scripts/find_new_models.py             # models released in the last 30 days
    python3 scripts/find_new_models.py --days 8    # for a weekly job
    python3 scripts/find_new_models.py --all       # no age limit
    python3 scripts/find_new_models.py --json      # the same report for another program

It looks in two places: OpenRouter (the `openrouter` adapter can run these right away) and Hugging Face (open
weights that the `local` adapter may be able to run). It compares them with the run.json files in results/.

Standard library only, no API key, no cost, and it writes nothing. Exit code 0 means the scan worked, even if it
found nothing; 1 means it failed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OPENROUTER_URL = "https://openrouter.ai/api/v1/models?input_modalities=audio"
HUGGING_FACE_URL = "https://huggingface.co/api/models?"
HUGGING_FACE_TASKS = ("audio-text-to-text", "any-to-any")
MIN_LIKES = 50  # Hugging Face gets many re-uploads and small fine-tunes every day; this keeps the real releases
FULL_RUN = 20   # items in a complete run
MAX_TOKENS = 16000  # what the openrouter adapter asks for by default
# Accept audio and can return text, but make music instead of answering questions about it.
MUSIC_GENERATORS = ("google/lyria",)


def get_json(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": "find-new-models"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def fetch_openrouter() -> list[dict]:
    models = get_json(OPENROUTER_URL)["data"]
    if not models:
        raise ValueError("OpenRouter returned no audio models, so its API has probably changed")
    return models


def fetch_hugging_face() -> list[dict]:
    """The 100 models that are trending now for each task that can include audio input."""
    queries = [{"pipeline_tag": task, "sort": "trendingScore", "direction": -1, "limit": 100}
               for task in HUGGING_FACE_TASKS]
    with ThreadPoolExecutor() as pool:
        pages = list(pool.map(lambda query: get_json(HUGGING_FACE_URL + urllib.parse.urlencode(query)), queries))
    if not all(pages):
        raise ValueError("Hugging Face returned an empty model list, so its API has probably changed")
    return [model for page in pages for model in page]


def models_with_runs(results_dir: Path) -> tuple[set[str], set[str]]:
    """Models that already have a complete run: (OpenRouter ids, names of local models)."""
    hosted, local = set(), set()
    for path in results_dir.glob("*/run.json"):
        run = json.loads(path.read_text())
        adapter = run["adapter"]
        failed = any(path.parent.glob("items/*/error.txt"))  # failed items count as completed in run.json
        if failed or run.get("n_items_completed", run["n_items"]) < FULL_RUN:
            continue
        if adapter["adapter"] == "openrouter":
            hosted.add(adapter["model"])
        elif adapter["adapter"] == "openai":
            hosted.add("openai/" + adapter["model"])
        elif adapter["adapter"] == "local":
            local.add(adapter["model"])
    return hosted, local


def plain(name: str) -> str:
    """Ollama's "gemma4:e4b" and Hugging Face's "google/gemma-4-E4B-it" both become "gemma4e4b"."""
    name = re.sub(r"-(it|instruct)$", "", name.lower().split("/")[-1])
    return re.sub(r"[^a-z0-9]", "", name)


def can_run(model: dict) -> bool:
    """True if the openrouter adapter can send this model a WAV and get text back."""
    model_id = model["id"]
    modalities = model["architecture"]
    return ({"audio", "text"} <= set(modalities["input_modalities"])  # the prompt is text
            and "text" in modalities["output_modalities"]
            # Batch-only variants ("...:batch") do not offer the endpoint that the adapter calls.
            and "/api/v1/chat/completions" in model.get("endpoints", ["/api/v1/chat/completions"])
            # "~" ids are "latest" aliases, and a price of -1 marks a router: neither is one fixed model.
            and not model_id.startswith("~")
            and float(model["pricing"]["prompt"]) >= 0
            and not model_id.startswith(MUSIC_GENERATORS))


def describe(model: dict, now: datetime) -> dict:
    """The facts about a model that matter for running it."""
    notes = []
    max_output = (model.get("top_provider") or {}).get("max_completion_tokens")
    if max_output and max_output < MAX_TOKENS:
        notes.append(f"output limit {max_output} tokens: add --max-tokens {max_output}")
    if "temperature" not in model.get("supported_parameters", ["temperature"]):
        notes.append("no temperature setting: add --no-temperature")
    if "audio" in model["architecture"]["output_modalities"]:
        notes.append("also outputs audio: check that it is a chat model")
    if model["id"].endswith(":free"):
        notes.append("free variant: expect rate limits")
    if model.get("expiration_date"):
        notes.append(f"goes away on {model['expiration_date']}")
    listed = datetime.fromtimestamp(model["created"], timezone.utc)
    pricing = model["pricing"]
    return {"id": model["id"], "listed": listed.date().isoformat(), "age_days": (now - listed).days,
            # USD per million tokens. Without a separate audio price, audio costs the same as text.
            "usd_per_m_audio_in": round(float(pricing.get("audio") or pricing["prompt"]) * 1e6, 4),
            "usd_per_m_out": round(float(pricing["completion"]) * 1e6, 4),
            "open_weights": model.get("hugging_face_id") or None, "notes": notes}


def is_release(model: dict) -> bool:
    """True for a model its makers published, False for a conversion, an adapter or something few people noticed."""
    tags = model.get("tags", [])
    derived = any(tag == "gguf" or tag.startswith(("base_model:quantized:", "base_model:adapter:")) for tag in tags)
    return model.get("likes", 0) >= MIN_LIKES and not derived


def scan(openrouter: list[dict], hugging_face: list[dict], tested: tuple[set[str], set[str]], days: int | None,
         now: datetime) -> dict:
    """Keep the untested models that are at most `days` old. `days=None` keeps all of them."""
    hosted, local = tested
    rows = [describe(model, now) for model in openrouter if can_run(model) and model["id"] not in hosted]
    rows.sort(key=lambda row: (row["age_days"], row["id"]))
    new = [row for row in rows if days is None or row["age_days"] <= days]

    on_openrouter = {model.get("hugging_face_id") for model in openrouter
                     if can_run(model) or model["id"] in hosted}
    open_weights = {}  # keyed by id, because a model can be in both task lists
    for model in hugging_face:
        created = datetime.fromisoformat(model["createdAt"])
        age = (now - created).days
        if (is_release(model) and (days is None or age <= days) and model["id"] not in on_openrouter
                and plain(model["id"]) not in {plain(name) for name in local}):
            open_weights[model["id"]] = {"id": model["id"], "released": created.date().isoformat(), "age_days": age,
                                         "likes": model["likes"], "task": model["pipeline_tag"]}
    return {"days": days, "openrouter": new, "openrouter_older": len(rows) - len(new),
            "open_weights": sorted(open_weights.values(), key=lambda row: (row["age_days"], row["id"]))}


def to_markdown(report: dict) -> str:
    period = "of any age" if report["days"] is None else f"from the last {report['days']} days"
    lines = [f"## On OpenRouter: {len(report['openrouter'])} untested {period}"]
    if report["openrouter"]:
        lines += ["", "| model | listed | $/M audio in | $/M out | open weights | notes |", "|---|---|---|---|---|---|"]
        lines += [f"| `{row['id']}` | {row['listed']} | {row['usd_per_m_audio_in']:g} | {row['usd_per_m_out']:g} "
                  f"| {row['open_weights'] or '-'} | {'; '.join(row['notes']) or '-'} |"
                  for row in report["openrouter"]]
    if report["openrouter_older"]:
        lines += ["", f"{report['openrouter_older']} older untested model(s) not shown; use --all to list them."]
    lines += ["", f"## Open weights only: {len(report['open_weights'])} to check {period}"]
    if report["open_weights"]:
        lines += ["", "Trending on Hugging Face. Not checked: audio input, and support in Ollama or llama.cpp.", "",
                  "| model | released | likes | task |", "|---|---|---|---|"]
        lines += [f"| [{row['id']}](https://huggingface.co/{row['id']}) | {row['released']} | {row['likes']} "
                  f"| {row['task']} |" for row in report["open_weights"]]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    period = parser.add_mutually_exclusive_group()
    period.add_argument("--days", type=int, default=30, help="how far back to look (default 30)")
    period.add_argument("--all", action="store_true", help="no age limit")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    args = parser.parse_args()
    try:
        openrouter, hugging_face = fetch_openrouter(), fetch_hugging_face()
    except (OSError, ValueError, KeyError) as error:
        print(f"The scan failed, so this says nothing about new models: {error}", file=sys.stderr)
        return 1
    report = scan(openrouter, hugging_face, models_with_runs(ROOT / "results"),
                  None if args.all else args.days, datetime.now(timezone.utc))
    print(json.dumps(report, indent=1) if args.json else to_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
