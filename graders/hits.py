"""Drum-hit scoring: did the model hear the right drum at the right time?

For each instrument class we pair predicted hits with true hits that are at most 50 ms apart,
then compute precision / recall / F1 (see `matching.prf`).

Two views are reported:
* primary       - 3 classes: kick, snare, cymbal (hi-hat counts as cymbal, toms are ignored)
* strict_4class - 4 classes: hi-hat and cymbal kept apart (diagnostic only)
"""
from __future__ import annotations

import statistics

from .config import MERGE_WINDOW_S, ONSET_TOL_S, PRIMARY_CLASS_MAP, SCORED_CLASSES, STRICT_CLASSES
from .matching import match_events, merge_close, prf


def _times_by_class(events: list[dict], classes: tuple[str, ...], mapping: dict | None) -> dict[str, list[float]]:
    """Group hit times by instrument class, e.g. {"kick": [0.0, 1.0], "snare": [0.5], ...}.

    `mapping` renames instruments first (hihat -> cymbal); instruments outside `classes` are dropped.
    """
    times: dict[str, list[float]] = {cls: [] for cls in classes}
    for event in events:
        cls = mapping.get(event["instrument"]) if mapping else event["instrument"]
        if cls in times:
            times[cls].append(float(event["time"]))
    # Hits of the same class that are almost simultaneous count as one hit.
    return {cls: merge_close(cls_times, MERGE_WINDOW_S) for cls, cls_times in times.items()}


def _score(gt_events: list[dict], pred_events: list[dict], classes: tuple[str, ...], mapping: dict | None) -> dict:
    gt_times = _times_by_class(gt_events, classes, mapping)
    pred_times = _times_by_class(pred_events, classes, mapping)

    per_class = {}
    offsets = []  # predicted time minus true time, for every matched hit (seconds)
    total_matched = total_gt = total_pred = 0
    for cls in classes:
        pairs = match_events(gt_times[cls], pred_times[cls], ONSET_TOL_S)
        per_class[cls] = prf(len(gt_times[cls]), len(pred_times[cls]), len(pairs))
        offsets += [pred_times[cls][pred_i] - gt_times[cls][gt_i] for gt_i, pred_i in pairs]
        total_matched += len(pairs)
        total_gt += len(gt_times[cls])
        total_pred += len(pred_times[cls])

    # micro = all hits pooled together (dominated by the many hi-hats);
    # macro = plain average of the per-class F1 scores (every instrument counts the same).
    micro = prf(total_gt, total_pred, total_matched)
    macro = sum(per_class[cls]["f1"] for cls in classes) / len(classes)
    timing = {"mean_abs_ms": 1000 * sum(abs(o) for o in offsets) / len(offsets) if offsets else None,
              "median_offset_ms": 1000 * statistics.median(offsets) if offsets else None}
    return {"per_class": per_class, "micro": micro, "macro_f1": macro, "timing": timing}


def score_hits(gt: dict, pred: dict | None) -> dict:
    """Score the predicted drum hits against the ground truth (`pred=None` = no usable answer)."""
    pred_events = pred["events"] if pred else []
    primary = _score(gt["events"], pred_events, SCORED_CLASSES, PRIMARY_CLASS_MAP)
    strict = _score(gt["events"], pred_events, STRICT_CLASSES, None)
    return {"primary": primary, "strict_4class": {"micro": strict["micro"], "macro_f1": strict["macro_f1"],
                                                  "per_class": strict["per_class"]}}
