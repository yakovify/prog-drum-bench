"""Build the public results website: a folder of static files that any web server can host.

    python site/build_site.py [--out _site]
    python -m http.server -d _site        # then open http://localhost:8000

Everything on the site comes from results/, dataset/, SPEC.md and docs/RUN_NOTES.md, so nothing is copied by hand and the
output folder is never committed. Scores are calculated from the raw answers of each run, and a run with
broken files stops the build, so the page that is online stays as it was. The page itself carries only the scores. The answers for a passage and
its audio are separate files that the browser downloads when a visitor asks for them:

    index.html            the page + scores (from site/index.html)
    run.html              one recorded run, clip by clip: run.html?run=<run folder> (from site/run.html)
    runs/<run folder>.json  the thinking text and the score of every clip in that run
    chart.svg             the chart in the README, drums only
    answers/<n>.json      passage n: the true drum hits and every model's answer
    audio/<n>-<cond>.mp3  passage n in one condition

Passages are numbered in these file names, not named: an id like p04_78_322 would give away the answer.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import posixpath
import re
import shutil
import sys
from pathlib import Path

import soundfile as sf

# This script lives outside the `benchmark` package, so Python must first be told where the
# project root is before `import benchmark...` works.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benchmark.charts import collect_chart_data, render_svg  # noqa: E402
from benchmark.generate import CONDITIONS  # noqa: E402
from benchmark.paths import DATASET_DIR, RESULTS_DIR  # noqa: E402
from benchmark.recorded import BadRun, read_json, score_answer  # noqa: E402
from benchmark.repeats import collect, summarize  # noqa: E402
from benchmark.safe_read import read_text  # noqa: E402
from graders.config import GRADER_VERSION, ONSET_TOL_S, PRIMARY_CLASS_MAP, SCORED_CLASSES  # noqa: E402
from graders.hits import _times_by_class  # noqa: E402
from graders.matching import match_events  # noqa: E402

SITE_DIR = ROOT / "site"
SITE_URL = "https://yakovify.github.io/prog-drum-bench/"
REPO_URL = "https://github.com/yakovify/prog-drum-bench/blob/main/"
STATIC_FILES = ("style.css", "common.js", "app.js", "run.js", "favicon.svg", "og.png")
METRICS = ("v0_score", "tempo_acc1", "meter_time_acc", "grouping_exact", "meter_change_f1", "hits_macro_f1")
MARKER = ".progdrumbench-site"  # a file that says "this folder was written by this script and may be replaced"
# Providers whose name is not just the capitalised first part of the label ("mistral/..." needs no entry).
MAKERS = {"openai": "OpenAI", "x-ai": "xAI", "mistralai": "Mistral", "meta-llama": "Meta", "deepseek": "DeepSeek",
          "nvidia": "NVIDIA"}
MAKER_BY_MODEL = {"gemma": "Google", "gemini": "Google", "gpt": "OpenAI", "qwen": "Qwen", "voxtral": "Mistral"}
AGENT_NAMES = {"claude": "Claude Code", "codex": "Codex", "antigravity": "Antigravity"}


def _maker(label: str) -> str:
    """Who made a model, from its label: "google/gemini-..." or, without a provider, "gemma4:e4b" or "gpt-audio"."""
    if "/" in label:
        provider = label.split("/")[0]
        return MAKERS.get(provider) or provider[:1].upper() + provider[1:]
    return next((maker for start, maker in MAKER_BY_MODEL.items() if label.startswith(start)), "Other")


def left_out(groups: dict[str, list[Path]], results_dir: Path) -> list[str]:
    """Run folders that are not on the site: unfinished, with a crashed item, or for another benchmark version."""
    used = {run_dir.name for run_dirs in groups.values() for run_dir in run_dirs}
    return sorted(path.name for path in results_dir.iterdir() if path.is_dir() and path.name not in used)


def _run_entry(run_dir: Path) -> dict:
    """What the page needs to link to one run folder, plus the agent's time and cost if it has any."""
    harness = read_json(run_dir / "run.json")["adapter"].get("harness") or {}
    entry = {"id": run_dir.name}
    if harness:
        entry["wall_s"] = harness.get("wall_clock_s")
        entry["done"] = (harness.get("coverage") or {}).get("present")
    return entry


def complete_runs(groups: dict[str, list[Path]], items: list[str]) -> dict[str, list[Path]]:
    """Only the runs that answered every item. `collect` lets partial baseline runs through (--limit, --passages)."""
    kept = {label: [run_dir for run_dir in run_dirs
                    if all((run_dir / "items" / item / "raw_response.txt").is_file() for item in items)]
            for label, run_dirs in groups.items()}
    return {label: run_dirs for label, run_dirs in kept.items() if run_dirs}


def build_models(groups: dict[str, list[Path]]) -> list[dict]:
    """Every configuration with its scores, cost, tokens, latency and run folders."""
    summary = summarize(groups)
    chart = {model["label"]: model for model in collect_chart_data()["models"]}
    models = []
    for label, run_dirs in groups.items():
        group = summary[label]
        harness, point = group.get("harness") or {}, chart.get(label, {})
        if group["track"] == "agent_harness":
            name = AGENT_NAMES.get(harness.get("agent"), harness.get("agent") or label)
        else:
            name = point.get("display", label)
        effort = point.get("effort", "default")
        models.append({
            "label": label, "track": group["track"], "name": name,
            "effort": harness.get("model") if harness else (None if effort == "default" else effort),
            "modality": harness.get("modality"),
            "family": point.get("family", label), "maker": _maker(label) if point else None,
            "cost": point.get("cost_per_run"), "tokens": point.get("tokens_per_item"),
            "latency": point.get("latency_s"),
            "scores": {condition: {metric: [round(stat["mean"], 4), round(stat["sd"], 4)]
                                   for metric in METRICS
                                   if (stat := group["stats"].get(condition, {}).get(metric))}
                       for condition in CONDITIONS},
            "runs": [_run_entry(run_dir) for run_dir in run_dirs],
        })
    return models


def _bars(bars: list[dict]) -> list[list]:
    return [[round(bar["start"], 3), bar.get("time_signature"), bar.get("grouping")] for bar in bars]


def _hits(gt_events: list[dict], events: list[dict]) -> list[list]:
    """Per drum class, a list of [time, 1 if it matches a true hit else 0], paired by the grader's own code."""
    truth = _times_by_class(gt_events, SCORED_CLASSES, PRIMARY_CLASS_MAP)
    predicted = _times_by_class(events, SCORED_CLASSES, PRIMARY_CLASS_MAP)
    rows = []
    for cls in SCORED_CLASSES:
        matched = {pred_i for _, pred_i in match_events(truth[cls], predicted[cls], ONSET_TOL_S)}
        rows.append([[round(time, 3), int(i in matched)] for i, time in enumerate(predicted[cls])])
    return rows


def _answer(item_dir: Path, gt: dict) -> dict:
    """One model's answer to one item, with the scores the grader gives it."""
    prediction, scores = score_answer(gt["passage_id"], read_text(item_dir / "raw_response.txt"))
    headline = scores["headline"]
    answer = {"scores": {metric: round(headline[metric], 4) for metric in METRICS if headline.get(metric) is not None}}
    if prediction:
        answer.update(tempo=prediction.get("tempo_bpm"), bars=_bars(prediction.get("bars", [])),
                      hits=_hits(gt["events"], prediction.get("events", [])))
    return answer


def build_answers(entry: dict, groups: dict[str, list[Path]]) -> dict:
    """Everything that is hidden until a visitor reveals a passage."""
    passage_id = entry["passage_id"]
    gt = json.loads((DATASET_DIR / "passages" / passage_id / "gt.json").read_text())
    return {
        "id": passage_id, "title": gt["title"], "description": gt["description"], "tempo": gt["tempo_bpm"],
        "bars": _bars(gt["bars"]), "hits": _hits(gt["events"], gt["events"]),
        "answers": {condition: {label: [_answer(run_dir / "items" / f"{passage_id}__{condition}", gt)
                                        for run_dir in run_dirs]
                                for label, run_dirs in groups.items()}
                    for condition in CONDITIONS},
    }


def _thinking_kind(adapter: dict) -> str:
    """What the saved thinking text is. Google and OpenAI return only a summary that they write; a local model's
    own text is saved whole. For other providers we do not know.
    https://ai.google.dev/gemini-api/docs/generate-content/thinking
    https://developers.openai.com/api/docs/guides/reasoning
    """
    if adapter["adapter"] == "local":
        return "full"
    if adapter["adapter"] == "openai" or (adapter.get("model") or "").startswith(("google/gemini", "openai/")):
        return "summary"
    return "unknown"


def build_run(run_dir: Path, entries: list[dict]) -> dict:
    """What the page of one run needs besides answers/<n>.json. Clips are keyed "<n>-<condition>"."""
    clips = {}
    for number, entry in enumerate(entries, 1):
        for condition in CONDITIONS:
            item_dir = run_dir / "items" / f"{entry['passage_id']}__{condition}"
            meta_path = item_dir / "meta.json"
            meta = (read_json(meta_path).get("response_meta") or {}) if meta_path.exists() else {}
            details = (meta.get("usage") or {}).get("completion_tokens_details") or {}
            _, scores = score_answer(entry["passage_id"], read_text(item_dir / "raw_response.txt"))
            # JSON can hold half a character (a lone surrogate), which cannot be written to a file.
            thinking = (meta.get("reasoning") or "").encode("utf-8", "replace").decode("utf-8").strip()
            clips[f"{number}-{condition}"] = {
                "score": round(scores["headline"]["v0_score"], 4), "thinking": thinking or None,
                "tokens": details.get("reasoning_tokens"), "cut_off": meta.get("finish_reason") == "length",
            }
    return {"thinking_kind": _thinking_kind(read_json(run_dir / "run.json")["adapter"]), "clips": clips}


def spec_changelog(spec: str) -> list[str]:
    """The bullet points of the SPEC "Changelog" section, as plain Markdown strings."""
    section = re.split(r"^## \d+\. Changelog$", spec, flags=re.M)[1].split("\n## ")[0]
    return [" ".join(item.split()) for item in re.split(r"^- ", section, flags=re.M)[1:]]


def results_log(models: list[dict]) -> list[dict]:
    """Which configurations were first run on which day, newest day first."""
    days: dict[str, list[str]] = {}
    for model in models:
        if model["track"] == "baseline":
            continue
        stamps = [run["id"][:8] for run in model["runs"] if re.match(r"\d{8}-", run["id"])]
        if not stamps:
            continue  # a run saved under a custom name has no date to show
        day = min(stamps)
        name = f"{model['name']} ({model['effort']})" if model["effort"] else model["name"]
        days.setdefault(f"{day[:4]}-{day[4:6]}-{day[6:]}", []).append(name)
    return [{"date": day, "added": sorted(names)} for day, names in sorted(days.items(), reverse=True)]


def _changelog_html(models: list[dict]) -> tuple[str, str]:
    def inline(text: str) -> str:
        return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(text))

    spec = "\n".join(f"<li>{inline(item)}</li>"
                     for item in reversed(spec_changelog((ROOT / "SPEC.md").read_text())))
    results = "\n".join(f'<li><time datetime="{day["date"]}">{day["date"]}</time> '
                        f'{html.escape(", ".join(day["added"]))}</li>' for day in results_log(models))
    return spec, results


def run_notes_html(notes: str) -> str:
    """docs/RUN_NOTES.md without its title and intro. Handles what that file uses: ## headings and "- " lists
    with **bold**, `code` and [links](relative/path)."""
    def link(match: re.Match) -> str:
        target = match[2]
        if not target.startswith("https://"):
            target = REPO_URL + posixpath.normpath(posixpath.join("docs", target))
        return f'<a href="{target}">{match[1]}</a>'

    def inline(text: str) -> str:
        text = re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(" ".join(text.split())))
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)

    sections = []
    for section in re.split(r"^## ", notes, flags=re.M)[1:]:
        heading, body = section.split("\n", 1)
        items = "\n".join(f"<li>{inline(item)}</li>" for item in re.split(r"^- ", body, flags=re.M)[1:])
        sections.append(f"<h3>{inline(heading)}</h3>\n<ul>\n{items}\n</ul>")
    return "\n".join(sections)


def write_mp3(wav: Path, mp3: Path) -> None:
    """Compress a WAV (about 1.5 MB) to an MP3 (about 0.1 MB)."""
    samples, rate = sf.read(wav)
    sf.write(mp3, samples, rate, format="MP3", subtype="MPEG_LAYER_III",
             compression_level=0.7, bitrate_mode="VARIABLE")


def _json(data) -> str:
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def build(out: Path, audio: bool = True) -> None:
    """Write the whole site into `out`, replacing what a previous build left there."""
    if out.exists():
        if not (out / MARKER).is_file():
            raise SystemExit(f"{out} exists and is not an earlier build of the site; choose another --out")
        shutil.rmtree(out)
    for folder in ("answers", "audio", "fonts", "runs"):
        (out / folder).mkdir(parents=True)
    (out / MARKER).touch()

    entries = json.loads((DATASET_DIR / "manifest.json").read_text())["passages"]
    groups = complete_runs(collect(RESULTS_DIR),
                           [f"{entry['passage_id']}__{condition}" for entry in entries for condition in CONDITIONS])
    for name in left_out(groups, RESULTS_DIR):
        print(f"left out: {name} (unfinished, has a crashed item, or is for another benchmark version)")
    models = build_models(groups)
    passages = []
    for number, entry in enumerate(entries, 1):
        answers = build_answers(entry, groups)
        (out / "answers" / f"{number}.json").write_text(_json(answers), encoding="utf-8")
        gt = json.loads((DATASET_DIR / "passages" / entry["passage_id"] / "gt.json").read_text())
        passages.append({"n": number, "difficulty": gt["difficulty"], "duration": gt["duration_s"]})
        if audio:
            for condition in CONDITIONS:
                write_mp3(DATASET_DIR / entry["conditions"][condition]["wav"], out / "audio" / f"{number}-{condition}.mp3")

    for run_dir in (run_dir for run_dirs in groups.values() for run_dir in run_dirs):
        (out / "runs" / f"{run_dir.name}.json").write_text(_json(build_run(run_dir, entries)), encoding="utf-8")

    for name in STATIC_FILES:
        shutil.copy(SITE_DIR / name, out / name)
    for font in (SITE_DIR / "fonts").iterdir():
        shutil.copy(font, out / "fonts" / font.name)

    (out / "chart.svg").write_text(render_svg(collect_chart_data(), "cost", "isolated_drums"), encoding="utf-8")

    # The ?v= suffix changes whenever the site does, so browsers never mix old and new files.
    version = hashlib.sha256()
    for path in sorted(path for path in out.rglob("*") if path.is_file()):
        version.update(path.read_bytes())
    spec_log, results = _changelog_html(models)
    values = {
        "{{DATA}}": _json({"models": models, "passages": passages}).replace("<", "\\u003c"),
        "{{RUN_NOTES}}": run_notes_html((ROOT / "docs" / "RUN_NOTES.md").read_text(encoding="utf-8")),
        "{{SPEC_CHANGELOG}}": spec_log, "{{RESULTS_LOG}}": results, "{{URL}}": SITE_URL,
        "{{GRADER}}": GRADER_VERSION.rsplit("grader.", 1)[-1], "{{V}}": version.hexdigest()[:10],
    }
    # All in one pass, so a model name that looks like a placeholder is not filled in.
    for name in ("index.html", "run.html"):
        page = (SITE_DIR / name).read_text(encoding="utf-8")
        page = re.sub("|".join(map(re.escape, values)), lambda match: values[match[0]], page)
        (out / name).write_text(page, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the results website.")
    parser.add_argument("--out", type=Path, default=ROOT / "_site", help="output folder (replaced on every build)")
    args = parser.parse_args()
    try:
        build(args.out)
    except BadRun as error:
        raise SystemExit(f"ERROR: {error}")
    size = sum(path.stat().st_size for path in args.out.rglob("*") if path.is_file())
    print(f"wrote {args.out} ({size / 1e6:.1f} MB; index.html {(args.out / 'index.html').stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":  # true only when this file is run directly
    main()
