"""Meter scoring: time signatures, where they change, where the bar lines are, and beat grouping.

Vocabulary used in this file:
* time signature - text such as "7/8": 7 eighth notes per bar.
* entry          - one item of the `bars` list: {"start": seconds, "time_signature": "7/8",
                   "grouping": [2, 2, 3] or None}. An entry stays in force until the next one starts.
* downbeat       - the first beat of a bar, i.e. a bar line.
* grouping       - how the beats inside a bar are felt, e.g. 7/8 as 2+2+3.
* gt / pred      - ground truth (the correct answer) / the model's prediction.
"""
from __future__ import annotations

from fractions import Fraction

from .config import DOWNBEAT_TOL_S, MAX_EXPANDED_BARS, METER_CHANGE_TOL_S, METER_GRID_S
from .matching import match_events, prf


def _by_start(bars: list[dict]) -> list[dict]:
    """The entries sorted by start time."""
    return sorted(bars, key=lambda entry: entry["start"])


def ts_frac(ts: str) -> Fraction:
    """"6/8" -> Fraction(3, 4). Two signatures with the same fraction have the same bar length."""
    numerator, denominator = ts.split("/")
    return Fraction(int(numerator), int(denominator))


def bar_seconds(ts: str, bpm: float) -> float:
    """Length in seconds of one bar of time signature `ts` at `bpm` quarter notes per minute."""
    numerator, denominator = (int(x) for x in ts.split("/"))
    quarter_notes_per_bar = numerator * (4 / denominator)
    return quarter_notes_per_bar * 60.0 / bpm


def segments(bars: list[dict]) -> list[dict]:
    """Sorted entries, dropping an entry that repeats the previous one (same signature and grouping)."""
    out: list[dict] = []
    for entry in _by_start(bars):
        grouping = tuple(entry["grouping"]) if entry.get("grouping") else None
        if out and out[-1]["time_signature"] == entry["time_signature"] and out[-1]["grouping"] == grouping:
            continue
        out.append({"start": entry["start"], "time_signature": entry["time_signature"], "grouping": grouping})
    return out


def ts_changes(bars: list[dict]) -> list[float]:
    """Times where the time signature differs from the previous entry (grouping-only changes do not count)."""
    change_times = []
    previous = None
    for entry in _by_start(bars):
        if previous is not None and entry["time_signature"] != previous:
            change_times.append(entry["start"])
        previous = entry["time_signature"]
    return change_times


def active_entry(bars_sorted: list[dict], t: float) -> dict | None:
    """The entry in force at time `t`: the last one that started at or before `t` (None if none has)."""
    current = None
    for entry in bars_sorted:
        if entry["start"] <= t + 1e-9:
            current = entry
        else:
            break
    return current


def expand_downbeats(bars: list[dict], bpm: float, end_s: float) -> list[float]:
    """All bar-line times implied by the entries and the tempo.

    A model may give one entry per section instead of one per bar, so each entry is repeated every
    bar length until the next entry starts (or the clip ends).
    """
    entries = _by_start(bars)
    downbeats: list[float] = []
    for i, entry in enumerate(entries):
        stop = entries[i + 1]["start"] if i + 1 < len(entries) else end_s
        bar_length = bar_seconds(entry["time_signature"], bpm) if bpm and bpm > 0 else 0
        t = entry["start"]
        downbeats.append(t)
        if bar_length <= 0.05:  # nonsense tempo: do not repeat (it would produce a flood of bar lines)
            continue
        t += bar_length
        while t < stop - DOWNBEAT_TOL_S and t < end_s - 1e-6 and len(downbeats) < MAX_EXPANDED_BARS:
            downbeats.append(t)
            t += bar_length
    return sorted(set(round(t, 6) for t in downbeats if t < end_s))


def _edit_distance(a: list[int], b: list[int]) -> int:
    """How many single edits (insert, delete or replace one number) turn list `a` into list `b`.

    This is the classic Levenshtein distance, computed row by row to save memory.
    """
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        diagonal, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            diagonal, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, diagonal + (x != y))
    return row[-1]


def _collapse_repeats(items: list) -> list:
    """Drop items equal to the one before: ["4/4", "4/4", "7/8", "4/4"] -> ["4/4", "7/8", "4/4"]."""
    return [item for i, item in enumerate(items) if i == 0 or item != items[i - 1]]


def _time_accuracy(gt_bars: list[dict], pred_bars: list[dict], end_s: float) -> tuple[float, float]:
    """Share of the clip's duration where the predicted time signature is right.

    We sample the clip every 10 ms and compare the signatures in force at each sample.
    Returns (strict, lenient): strict needs the same text ("3/4" == "3/4"); lenient only needs the
    same bar length ("6/8" matches "3/4").
    """
    n_samples = max(1, int(round(end_s / METER_GRID_S)))
    strict = lenient = 0
    for k in range(n_samples):
        t = (k + 0.5) * METER_GRID_S
        gt_ts = active_entry(gt_bars, t)["time_signature"]
        pred_entry = active_entry(pred_bars, t) if pred_bars else None
        if pred_entry is not None:
            strict += pred_entry["time_signature"] == gt_ts  # True counts as 1, False as 0
            lenient += ts_frac(pred_entry["time_signature"]) == ts_frac(gt_ts)
    return strict / n_samples, lenient / n_samples


def _grouping_score(gt_bars: list[dict], pred_bars: list[dict], gt_bpm: float) -> dict:
    """Compare beat groupings, only on the true bars that define a grouping.

    For each such bar we take the predicted entry in force at the middle of the bar.
    """
    grouped_bars = [bar for bar in gt_bars if bar.get("grouping")]
    exact, distances = [], []
    for bar in grouped_bars:
        middle = bar["start"] + 0.5 * (bar_seconds(bar["time_signature"], gt_bpm))
        pred_entry = active_entry(pred_bars, middle) if pred_bars else None
        pred_grouping = list(pred_entry["grouping"]) if pred_entry and pred_entry.get("grouping") else []
        gt_grouping = list(bar["grouping"])
        exact.append(float(pred_grouping == gt_grouping))
        # Edit distance scaled to 0..1 (0 = identical, 1 = completely different).
        distances.append(_edit_distance(pred_grouping, gt_grouping) / max(len(pred_grouping), len(gt_grouping)))
    return {"scored": bool(grouped_bars), "n_bars": len(grouped_bars),
            "exact": sum(exact) / len(exact) if grouped_bars else None,
            "edit_distance": sum(distances) / len(distances) if grouped_bars else None}


def score_meter(gt: dict, pred: dict | None) -> dict:
    """All meter-related scores for one item (`pred=None` = no usable answer)."""
    gt_bars = _by_start(gt["bars"])
    end_s = gt["music_end_s"]
    pred_bars = _by_start(pred["bars"]) if pred else []
    pred_bpm = pred.get("tempo_bpm") if pred else None

    # 1) How much of the time is the time signature right?
    time_acc, bar_length_acc = _time_accuracy(gt_bars, pred_bars, end_s)

    # 2) Is the order of time signatures exactly right (and no extra changes)?
    gt_sequence = _collapse_repeats([bar["time_signature"] for bar in gt_bars])
    pred_sequence = _collapse_repeats([bar["time_signature"] for bar in pred_bars])
    sequence_exact = float(gt_sequence == pred_sequence)

    # 3) Are the meter changes at the right times (within 100 ms)?
    gt_changes, pred_changes = ts_changes(gt_bars), ts_changes(pred_bars)
    matched_changes = match_events(gt_changes, pred_changes, METER_CHANGE_TOL_S)
    change = prf(len(gt_changes), len(pred_changes), len(matched_changes))
    change.update({"n_gt": len(gt_changes), "n_pred": len(pred_changes)})

    # 4) Are the bar lines at the right times (within 70 ms)? The predicted bar lines are worked out
    #    from the predicted entries plus the predicted tempo.
    gt_downbeats = [bar["start"] for bar in gt_bars]
    pred_downbeats = expand_downbeats(pred_bars, pred_bpm, end_s) if pred_bars and pred_bpm else []
    matched_downbeats = match_events(gt_downbeats, pred_downbeats, DOWNBEAT_TOL_S)
    downbeat = prf(len(gt_downbeats), len(pred_downbeats), len(matched_downbeats))

    # 5) Is the beat grouping right (e.g. 7/8 felt as 2+2+3)?
    grouping = _grouping_score(gt_bars, pred_bars, gt["tempo_bpm"])

    return {"time_acc": time_acc, "bar_length_acc": bar_length_acc, "sequence_exact": sequence_exact,
            "gt_sequence": gt_sequence, "pred_sequence": pred_sequence, "change": change, "downbeat": downbeat,
            "grouping": grouping}
