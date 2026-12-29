"""Generate CursorBench-style Pareto charts (SVG) for ProgDrumBench.

    .venv/bin/python viewer/build_charts.py

Writes static vector charts into docs/charts/:
  - score_vs_cost.svg     (v0_score vs average cost per full run, reversed X)
  - score_vs_tokens.svg   (v0_score vs average output tokens per item, reversed X)
  - score_vs_latency.svg  (v0_score vs average latency per item, reversed X)

Also exposes `collect_chart_data()` so viewer/build_viewer.py embeds the exact
same model metrics, family groupings, and palette into the interactive viewer.
"""
from __future__ import annotations

import html
import json
import math
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benchmark.generate import CONDITIONS  # noqa: E402
from benchmark.paths import RESULTS_DIR  # noqa: E402
from benchmark.repeats import BASELINE_ADAPTERS, collect, run_track, summarize  # noqa: E402

CHARTS_DIR = ROOT / "docs" / "charts"

# Warm editorial per-family palette inspired by CursorBench.
FAMILY_STYLE: dict[str, tuple[str, str]] = {
    "openai/gpt-6.3-astra": ("GPT-6.3 Astra", "#c96b43"),
    "openai/gpt-audio": ("GPT-Audio", "#b54949"),
    "google/gemini-4-carbon": ("Gemini 4 Carbon", "#6d5bd0"),
    "google/gemini-4-argon": ("Gemini 4 Argon", "#2f8f83"),
    "google/gemini-4-neon": ("Gemini 4 Neon", "#8b5cf6"),
    "google/gemini-4-hydrogen": ("Gemini 4 Hydrogen", "#4a88c7"),
    "google/gemini-helium": ("Gemini Helium", "#1e96a8"),
    "google/gemini-2.5-pro": ("Gemini 2.5 Pro", "#5b7399"),
    "google/gemini-3.8-flash": ("Gemini 3.8 Flash", "#c86b8e"),
    "google/gemini-3.1-pro-preview": ("Gemini 3.1 Pro", "#a68a38"),
    "gemma4:e4b": ("Gemma 4 E4B", "#3c3b38"),
}
FALLBACK_COLORS = ("#5c7c99", "#b06d4f", "#5e8c61", "#8c5e8a", "#9c7c38")

_CONFIG_RE = re.compile(r"^(?P<base>.+?)(?:\s+\[(?P<effort>[^\]]+)\])?(?:\s+@(?P<ver>\S+))?$")
EFFORT_ORDER = {"none": -2, "minimal": -1, "low": 0, "medium": 1, "default": 2, "high": 3, "xhigh": 4, "max": 5}


def _nice_ticks(actual_max: float, default_ticks: list[float]) -> list[float]:
    """Return 5–7 clean descending ticks from >= actual_max down to 0."""
    if actual_max <= default_ticks[0]:
        return list(default_ticks)
    raw_step = actual_max / 6.0
    mag = 10 ** math.floor(math.log10(raw_step))
    norm = raw_step / mag
    step = (1.0 if norm <= 1.0 else 2.0 if norm <= 2.0 else 2.5 if norm <= 2.5 else 5.0 if norm <= 5.0 else 10.0) * mag
    top = math.ceil(actual_max / step) * step
    n_steps = int(round(top / step))
    return [round(max(0.0, top - i * step), 4) for i in range(n_steps + 1)]


def parse_config_label(label: str) -> tuple[str, str]:
    """Split 'google/gemini-4-carbon [effort=low]' into ('google/gemini-4-carbon', 'low')."""
    m = _CONFIG_RE.match(label.strip())
    if not m:
        return label, "default"
    base = m.group("base")
    effort = m.group("effort") or "default"
    if effort.startswith("effort="):
        effort = effort.split("=", 1)[1]
    return base, effort


def _group_track(run_dirs: list[Path], label: str) -> str:
    for d in run_dirs:
        rj = d / "run.json"
        if rj.exists():
            return run_track(json.loads(rj.read_text()))
    if label in BASELINE_ADAPTERS:
        return "baseline"
    if label.startswith("harness_"):
        return "agent_harness"
    return "native_audio"


def readable_name(slug: str) -> str:
    """A display name for a model without an entry in FAMILY_STYLE: 'claude-audio-5-6' -> 'Claude Audio 5.6'."""
    slug = re.sub(r"(?<!\d-)(?<!\d)(\d{1,2})-(\d{1,2})(?![\w-])", r"\1.\2", slug)  # a version, not a date
    words = [word[:1].upper() + word[1:] for word in re.split(r"[-_: ]+", slug) if word]
    return re.sub(r"\bGpt ", "GPT-", " ".join(words))


def _family_display_and_color(base: str, idx: int) -> tuple[str, str]:
    if base in FAMILY_STYLE:
        return FAMILY_STYLE[base]
    short = base.split("/", 1)[-1]
    return readable_name(short), FALLBACK_COLORS[idx % len(FALLBACK_COLORS)]


def collect_chart_data(results_dir: Path = RESULTS_DIR) -> dict:
    """Return structured chart data (native models + reference baselines + separate harnesses)."""
    groups = collect(results_dir)
    summary = summarize(groups)

    models: list[dict] = []
    baselines: dict[str, dict] = {}
    harnesses: list[dict] = []
    color_idx = 0

    for label, run_dirs in sorted(groups.items()):
        track = _group_track(run_dirs, label)
        stats = summary[label]["stats"]
        scores = {
            c: {
                "mean": (stats.get(c, {}).get("v0_score") or {}).get("mean"),
                "sd": (stats.get(c, {}).get("v0_score") or {}).get("sd", 0.0),
            }
            for c in CONDITIONS
        }

        if track == "baseline":
            baselines[label] = {"label": label, "scores": scores}
            continue

        if track == "agent_harness":
            harnesses.append({
                "label": label,
                "n_runs": len(run_dirs),
                "harness": summary[label].get("harness"),
                "scores": scores,
            })
            continue

        run_costs: list[float] = []
        run_tokens: list[float] = []
        run_latencies: list[float] = []
        for run_dir in run_dirs:
            run_meta = json.loads((run_dir / "run.json").read_text())
            # The OpenAI API reports tokens but no price, so its total of 0 means "unknown", not "free".
            if run_meta.get("total_cost_usd") is not None and run_meta["adapter"].get("adapter") != "openai":
                run_costs.append(float(run_meta["total_cost_usd"]))
            item_tokens: list[float] = []
            item_lats: list[float] = []
            items_dir = run_dir / "items"
            if items_dir.exists():
                for item_dir in items_dir.iterdir():
                    meta_path = item_dir / "meta.json"
                    if not meta_path.exists():
                        continue
                    meta = json.loads(meta_path.read_text())
                    rm = meta.get("response_meta") or {}
                    usage = rm.get("usage") or {}
                    if usage.get("completion_tokens") is not None:
                        item_tokens.append(float(usage["completion_tokens"]))
                    if rm.get("latency_s") is not None:
                        item_lats.append(float(rm["latency_s"]))
            if item_tokens:
                run_tokens.append(statistics.mean(item_tokens))
            if item_lats:
                run_latencies.append(statistics.mean(item_lats))

        base, effort = parse_config_label(label)
        display, color = _family_display_and_color(base, color_idx)
        color_idx += 1

        models.append({
            "label": label,
            "family": base,
            "display": display,
            "effort": effort,
            "color": color,
            "n_runs": len(run_dirs),
            "cost_per_run": round(statistics.mean(run_costs), 4) if run_costs else None,
            "tokens_per_item": round(statistics.mean(run_tokens)) if run_tokens else None,
            "latency_s": round(statistics.mean(run_latencies), 1) if run_latencies else None,
            "scores": scores,
        })

    models.sort(key=lambda m: -(m["scores"]["full_mix"]["mean"] or 0.0))
    harnesses.sort(key=lambda h: -(h["scores"]["full_mix"]["mean"] or 0.0))
    return {"models": models, "baselines": baselines, "harnesses": harnesses}


METRICS = {
    "cost": {
        "field": "cost_per_run",
        "x_label": "Average cost per full run (USD) — cheaper to the right →",
        "filename": "score_vs_cost.svg",
        "ticks": [2.0, 1.5, 1.0, 0.5, 0.0],
        "fmt": lambda v: f"${v:.2f}" if v > 0 else "$0",
    },
    "tokens": {
        "field": "tokens_per_item",
        "x_label": "Average output tokens per item — fewer to the right →",
        "filename": "score_vs_tokens.svg",
        "ticks": [6000, 5000, 4000, 3000, 2000, 1000, 0],
        "fmt": lambda v: f"{int(round(v / 1000))}k" if v >= 1000 else "0",
    },
    "latency": {
        "field": "latency_s",
        "x_label": "Average latency per item — faster to the right →",
        "filename": "score_vs_latency.svg",
        "ticks": [150, 120, 90, 60, 30, 0],
        "fmt": lambda v: f"{int(round(v))}s" if v > 0 else "0s",
    },
}


def _place_labels(
    points: list[dict],
    plot_left: float,
    plot_right: float,
    plot_top: float,
    plot_bottom: float,
    reserved_boxes: list[tuple[float, float, float, float]] | None = None,
) -> list[dict]:
    """Greedy non-overlapping label placement around each point."""
    placed_boxes: list[tuple[float, float, float, float]] = list(reserved_boxes or [])
    # Reserve small boxes around every plotted point so labels avoid dots.
    dot_boxes = [(p["px"] - 6, p["py"] - 6, p["px"] + 6, p["py"] + 6) for p in points]

    # Candidate offsets: (dx, dy, text_anchor)
    candidates = [
        (10, 4, "start"),
        (-10, 4, "end"),
        (0, -11, "middle"),
        (0, 17, "middle"),
        (10, -9, "start"),
        (-10, -9, "end"),
        (10, 15, "start"),
        (-10, 15, "end"),
        (14, -17, "start"),
        (-14, -17, "end"),
        (14, 21, "start"),
        (-14, 21, "end"),
        (0, -23, "middle"),
        (0, 28, "middle"),
    ]

    def box_for(px: float, py: float, dx: float, dy: float, anchor: str, w: float, h: float) -> tuple[float, float, float, float]:
        tx, ty = px + dx, py + dy
        if anchor == "start":
            x0, x1 = tx, tx + w
        elif anchor == "end":
            x0, x1 = tx - w, tx
        else:
            x0, x1 = tx - w / 2, tx + w / 2
        return (x0, ty - h + 3, x1, ty + 3)

    def overlap_area(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
        ox = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
        oy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
        return ox * oy

    placements: list[dict] = []
    # Place highest-scoring models first so leaders get prime label spots.
    for p in sorted(points, key=lambda pt: pt["py"]):
        text = p["label_text"]
        w = max(36.0, len(text) * 6.5 + 4.0)
        h = 13.0
        best = None
        best_cost = math.inf
        for dx, dy, anchor in candidates:
            b = box_for(p["px"], p["py"], dx, dy, anchor, w, h)
            # Stay inside plot area (allow slight margin on left/right inside SVG).
            oob = (
                max(0.0, (plot_left - 4) - b[0]) * 50
                + max(0.0, b[2] - (plot_right + 14)) * 50
                + max(0.0, (plot_top + 12) - b[1]) * 50
                + max(0.0, b[3] - (plot_bottom - 2)) * 50
            )
            hit_label = sum(overlap_area((b[0] - 3, b[1] - 2, b[2] + 3, b[3] + 2), pb) for pb in placed_boxes) * 20
            hit_dot = sum(overlap_area(b, db) for db in dot_boxes) * 15
            dist = math.hypot(dx, dy) * 0.15
            cost = oob + hit_label + hit_dot + dist
            if cost < best_cost:
                best_cost = cost
                best = (dx, dy, anchor, b)
        dx, dy, anchor, b = best
        placed_boxes.append(b)
        placements.append({
            "point": p,
            "tx": p["px"] + dx,
            "ty": p["py"] + dy,
            "anchor": anchor,
            "leader": math.hypot(dx, dy) > 15.5,
        })
    return placements


def render_svg(data: dict, metric_key: str, condition: str = "full_mix") -> str:
    """Render one CursorBench-style SVG chart."""
    cfg = METRICS[metric_key]
    field = cfg["field"]
    ticks_x: list[float] = list(cfg["ticks"])
    max_x = ticks_x[0]

    # Auto-expand X axis with clean ticks if any model exceeds the default range.
    valid_models = [m for m in data["models"] if m.get(field) is not None and m["scores"][condition]["mean"] is not None]
    if valid_models:
        actual_max = max(float(m[field]) for m in valid_models)
        ticks_x = _nice_ticks(actual_max, ticks_x)
        max_x = ticks_x[0]

    W, H = 900, 520
    pad_l, pad_r, pad_t, pad_b = 76, 44, 62, 76
    pw = W - pad_l - pad_r
    ph = H - pad_t - pad_b

    y_min, y_max = 0.0, 0.45
    y_ticks = [0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45]

    def sx(val: float) -> float:
        # Reversed X: max_x on the left, 0 on the right (better = top-right).
        return pad_l + (1.0 - val / max_x) * pw

    def sy(score: float) -> float:
        return pad_t + (1.0 - (score - y_min) / (y_max - y_min)) * ph

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
        f'aria-label="ProgDrumBench v0 score vs {metric_key} ({condition.replace("_", " ")})">',
        "<style>",
        "  text { font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', sans-serif; }",
        "  .tick { font-size: 11.5px; fill: #76726a; font-variant-numeric: tabular-nums; }",
        "  .axis-title { font-size: 12.5px; fill: #57534e; font-weight: 500; }",
        "  .chart-title { font-size: 13px; fill: #44403c; font-weight: 600; }",
        "  .chart-sub { font-size: 11.5px; fill: #8a857c; }",
        "  .ref-label { font-size: 10.5px; fill: #8a857c; font-style: italic; paint-order: stroke; stroke: #ffffff; stroke-width: 3px; stroke-linejoin: round; }",
        "  .pt-label { font-size: 11px; font-weight: 500; paint-order: stroke; stroke: #ffffff; stroke-width: 3.2px; stroke-linejoin: round; }",
        "</style>",
        # Warm editorial outer canvas + crisp white chart card
        f'<rect width="{W}" height="{H}" fill="#faf9f6"/>',
        f'<rect x="16" y="16" width="{W - 32}" height="{H - 32}" rx="8" fill="#ffffff" stroke="#e8e5de" stroke-width="1"/>',
    ]

    # Gridlines & Y ticks
    for yt in y_ticks:
        y = sy(yt)
        stroke = "#e9e6df" if yt == 0.0 else "#f2f0ea"
        parts.append(f'<line x1="{pad_l:.1f}" y1="{y:.1f}" x2="{W - pad_r:.1f}" y2="{y:.1f}" stroke="{stroke}" stroke-width="1"/>')
        parts.append(f'<text class="tick" x="{pad_l - 10:.1f}" y="{y + 4:.1f}" text-anchor="end">{int(round(yt * 100))}%</text>')

    # Vertical gridlines & X ticks
    for xt in ticks_x:
        x = sx(xt)
        parts.append(f'<line x1="{x:.1f}" y1="{pad_t:.1f}" x2="{x:.1f}" y2="{H - pad_b:.1f}" stroke="#f5f3ee" stroke-width="1"/>')
        parts.append(f'<text class="tick" x="{x:.1f}" y="{H - pad_b + 20:.1f}" text-anchor="middle">{html.escape(cfg["fmt"](xt))}</text>')

    # Top-left title tucked beside top Y tick (CursorBench layout)
    cond_txt = "full mix" if condition == "full_mix" else "isolated drums"
    parts.append(f'<text class="chart-title" x="{pad_l + 4:.1f}" y="{pad_t - 16:.1f}">ProgDrumBench v0 score ({cond_txt})</text>')
    parts.append(f'<text class="chart-sub" x="{W - pad_r:.1f}" y="{pad_t - 16:.1f}" text-anchor="end">Better → top-right · mean ± sd across repeats</text>')
    parts.append(f'<text class="axis-title" x="{pad_l + pw / 2:.1f}" y="{H - 26:.1f}" text-anchor="middle">{html.escape(cfg["x_label"])}</text>')

    # Reference baselines (onset ceiling & constant audio-blind floor)
    ref_boxes: list[tuple[float, float, float, float]] = []
    ref_specs = [
        ("onset", "onset signal baseline", "#9b968d"),
        ("constant", "audio-blind floor (constant)", "#b5afa5"),
    ]
    for key, rlabel, rcol in ref_specs:
        b = data["baselines"].get(key)
        if not b:
            continue
        val = b["scores"][condition]["mean"]
        if val is None:
            continue
        ry = sy(val)
        rtxt = f"{rlabel} ({val * 100:.1f}%)"
        parts.append(
            f'<line x1="{pad_l:.1f}" y1="{ry:.1f}" x2="{W - pad_r:.1f}" y2="{ry:.1f}" '
            f'stroke="{rcol}" stroke-width="1.1" stroke-dasharray="4 4"/>'
        )
        parts.append(
            f'<text class="ref-label" x="{pad_l + 6:.1f}" y="{ry - 5:.1f}">'
            f'{html.escape(rtxt)}</text>'
        )
        ref_boxes.append((pad_l + 4, ry - 18, pad_l + 6 + len(rtxt) * 6.0, ry + 2))

    # Group models by family so multi-effort configs connect into CursorBench-style curves.
    by_family: dict[str, list[dict]] = defaultdict(list)
    for m in valid_models:
        by_family[m["family"]].append(m)

    label_points: list[dict] = []
    for family, members in by_family.items():
        members.sort(key=lambda m: (EFFORT_ORDER.get(m["effort"], 99), float(m[field])))
        color = members[0]["color"]
        if len(members) > 1:
            pts_str = " ".join(f"{sx(float(m[field])):.1f},{sy(m['scores'][condition]['mean']):.1f}" for m in members)
            parts.append(
                f'<polyline points="{pts_str}" fill="none" stroke="{color}" stroke-width="1.5" stroke-opacity="0.55"/>'
            )

        best_member = max(members, key=lambda m: m["scores"][condition]["mean"])
        for m in members:
            val_x = float(m[field])
            sc = m["scores"][condition]["mean"]
            sd = m["scores"][condition]["sd"] or 0.0
            px, py = sx(val_x), sy(sc)
            is_primary = m is best_member

            # Subtle ±sd whisker for multi-run configs
            if m["n_runs"] > 1 and sd > 0.004:
                y_hi = sy(min(y_max, sc + sd))
                y_lo = sy(max(y_min, sc - sd))
                parts.append(
                    f'<line x1="{px:.1f}" y1="{y_hi:.1f}" x2="{px:.1f}" y2="{y_lo:.1f}" '
                    f'stroke="{color}" stroke-width="1.2" stroke-opacity="0.32"/>'
                )

            r = 4.2 if is_primary else 3.3
            op = "1.0" if is_primary else "0.55"
            parts.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r}" fill="{color}" fill-opacity="{op}" '
                f'stroke="#ffffff" stroke-width="1.1"/>'
            )
            if is_primary:
                label_points.append({
                    "px": px,
                    "py": py,
                    "color": color,
                    "label_text": m["display"],
                })

    # Direct non-overlapping labels (CursorBench style)
    placements = _place_labels(label_points, pad_l, W - pad_r, pad_t, H - pad_b, reserved_boxes=ref_boxes)
    for pl in placements:
        p = pl["point"]
        if pl["leader"]:
            parts.append(
                f'<line x1="{p["px"]:.1f}" y1="{p["py"]:.1f}" x2="{pl["tx"]:.1f}" y2="{pl["ty"] - 3:.1f}" '
                f'stroke="{p["color"]}" stroke-width="0.8" stroke-opacity="0.45"/>'
            )
        parts.append(
            f'<text class="pt-label" x="{pl["tx"]:.1f}" y="{pl["ty"]:.1f}" '
            f'text-anchor="{pl["anchor"]}" fill="{p["color"]}">{html.escape(p["label_text"])}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def build_all(out_dir: Path = CHARTS_DIR, results_dir: Path = RESULTS_DIR) -> list[Path]:
    """Build all three static SVG charts into `out_dir`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    data = collect_chart_data(results_dir)
    written: list[Path] = []
    for key, cfg in METRICS.items():
        path = out_dir / cfg["filename"]
        path.write_text(render_svg(data, key, condition="full_mix"))
        written.append(path)
    return written


def main() -> None:
    written = build_all()
    for p in written:
        print(f"wrote {p.relative_to(ROOT)} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
