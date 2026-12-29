"""Build viewer/progdrumbench_viewer.html: one self-contained web page for browsing the results.

    python viewer/build_viewer.py [--kbps 48]

The page is viewer/template.html with all the data pasted in: the passages (ground truth plus
the audio, compressed to MP3 and stored as text) and every model's answers and scores. Because
everything is inside the one file, it can be opened or shared without a server.

Needs ffmpeg on PATH. Includes every complete run that benchmark.repeats groups (all repeats),
plus baselines.
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

# This script lives outside the `benchmark` package, so Python must first be told where the
# project root is before `import benchmark...` works.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benchmark.generate import CONDITIONS  # noqa: E402
from benchmark.paths import DATASET_DIR, RESULTS_DIR  # noqa: E402,F401
from benchmark.repeats import collect, summarize  # noqa: E402
from graders.config import GRADER_VERSION  # noqa: E402
from viewer.build_charts import collect_chart_data  # noqa: E402

OUT = ROOT / "viewer" / "progdrumbench_viewer.html"
LEADERBOARD_METRICS = ("v0_score", "tempo_acc1", "meter_time_acc", "grouping_exact", "meter_change_f1",
                       "hits_macro_f1")

# The page gets short key names ("ts", "g") and [time, instrument] pairs to keep the file small.


def mp3_b64(wav: Path, kbps: int) -> str:
    """Convert a WAV to a small mono MP3 with ffmpeg and return it as base64 text."""
    with tempfile.TemporaryDirectory() as temp_dir:
        mp3 = Path(temp_dir) / "a.mp3"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-ac", "1", "-ar", "22050",
                        "-b:a", f"{kbps}k", str(mp3)], check=True)
        return base64.b64encode(mp3.read_bytes()).decode()


def _slim_bars(bars: list[dict]) -> list[dict]:
    return [{"start": bar["start"], "ts": bar.get("time_signature"), "g": bar.get("grouping")} for bar in bars]


def _slim_events(events: list[dict]) -> list[list]:
    return [[round(event["time"], 3), event["instrument"]] for event in events]


def slim_pred(prediction: dict | None) -> dict | None:
    """A model's prediction in the compact form the page uses (None if there is no prediction)."""
    if not prediction:
        return None
    return {"tempo_bpm": prediction.get("tempo_bpm"), "bars": _slim_bars(prediction.get("bars", [])),
            "events": _slim_events(prediction.get("events", []))}


def _passages(kbps: int) -> list[dict]:
    """Every passage: its ground truth and its two audio files."""
    manifest = json.loads((DATASET_DIR / "manifest.json").read_text())
    passages = []
    for number, entry in enumerate(manifest["passages"], 1):  # count from 1
        passage_id = entry["passage_id"]
        gt = json.loads((DATASET_DIR / "passages" / passage_id / "gt.json").read_text())
        audio = {condition: mp3_b64(DATASET_DIR / entry["conditions"][condition]["wav"], kbps)
                 for condition in CONDITIONS}
        passages.append({
            "id": passage_id, "n": number, "title": gt["title"], "difficulty": gt["difficulty"],
            "description": gt["description"], "duration": gt["duration_s"], "music_end": gt["music_end_s"],
            "tempo_bpm": gt["tempo_bpm"], "bars": _slim_bars(gt["bars"]), "events": _slim_events(gt["events"]),
            "audio": audio,
        })
    return passages


def _run(run_dir: Path) -> dict:
    """One run: for every item the prediction and its two main scores."""
    items = {}
    for item_dir in sorted((run_dir / "items").iterdir()):
        prediction_path = item_dir / "prediction.json"
        prediction = json.loads(prediction_path.read_text()) if prediction_path.exists() else None
        headline = json.loads((item_dir / "scores.json").read_text())["headline"]
        items[item_dir.name] = {
            "pred": slim_pred(prediction), "v0": headline["v0_score"], "hitsF1": headline["hits_macro_f1"],
            # With no usable prediction, show the end of the raw answer so the failure can be seen.
            "raw_head": None if prediction else (item_dir / "raw_response.txt").read_text()[-300:]}
    return {"run_id": run_dir.name, "items": items}


def _harness_display(label: str, harness: dict | None) -> str:
    if harness and harness.get("agent"):
        agent = str(harness["agent"]).capitalize()
        model = harness.get("model") or ""
        return f"{agent} ({model})" if model else agent
    return label


def _models() -> list[dict]:
    """Every configuration (native model, baseline, or agent harness) with runs and leaderboard numbers."""
    groups = collect()
    summary = summarize(groups)
    chart_index = {m["label"]: m for m in collect_chart_data()["models"]}
    models = []
    for label, run_dirs in groups.items():
        group = summary[label]
        track = group.get("track", "native_audio")
        stats = group["stats"]
        leaderboard = {condition: {metric: stats.get(condition, {}).get(metric) for metric in LEADERBOARD_METRICS}
                       for condition in CONDITIONS}
        cm = chart_index.get(label)
        harness = group.get("harness")
        if track == "agent_harness":
            display = _harness_display(label, harness)
            color = "#2f6f5e"
        elif cm:
            display = cm["display"]
            color = cm["color"]
        else:
            display = label
            color = "#8a857c"
        models.append({
            "label": label,
            "track": track,
            "n_runs": len(run_dirs),
            "baseline": track == "baseline",
            "harness": harness,
            "family": cm["family"] if cm else label,
            "display": display,
            "effort": cm["effort"] if cm else None,
            "color": color,
            "cost_per_run": cm["cost_per_run"] if cm else None,
            "tokens_per_item": cm["tokens_per_item"] if cm else None,
            "latency_s": cm["latency_s"] if cm else None,
            "lb": leaderboard,
            "runs": [_run(run_dir) for run_dir in run_dirs],
        })
    models.sort(key=lambda model: -(model["lb"]["full_mix"]["v0_score"] or {}).get("mean", 0))
    return models


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kbps", type=int, default=48, help="MP3 bitrate; lower = smaller file")
    args = parser.parse_args()
    data = {"grader_version": GRADER_VERSION, "passages": _passages(args.kbps), "models": _models()}
    # The template contains the placeholder /*__DATA__*/null; replace it with the real data.
    template = (ROOT / "viewer" / "template.html").read_text()
    OUT.write_text(template.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":"))))
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.2f} MB), {len(data['passages'])} passages, "
          f"{len(data['models'])} configs")


if __name__ == "__main__":  # true only when this file is run directly
    main()
