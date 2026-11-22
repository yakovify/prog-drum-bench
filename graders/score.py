"""Top-level grading.

* `grade`     - one (ground truth, cleaned-up prediction) pair -> all scores for that item.
* `aggregate` - many graded items -> averages per condition and difficulty.

The "headline" is the short list of numbers shown in summaries; the detailed breakdowns are kept
next to it under "tempo", "meter" and "hits".
"""
from __future__ import annotations

from collections import defaultdict

from .config import GRADER_VERSION
from .hits import score_hits
from .meter import score_meter, ts_changes
from .tempo import score_tempo

# Names of the headline metrics, in the order they are reported.
HEADLINE = ("tempo_acc1", "tempo_acc2", "meter_time_acc", "meter_seq_exact", "meter_change_f1",
            "meter_false_change", "downbeat_f1", "grouping_exact", "hits_macro_f1", "hits_micro_f1", "hits_strict4_micro_f1", "v0_score")


def _failed_headline(gt: dict) -> dict:
    """Headline for an answer that could not be parsed: 0 everywhere.

    Metrics that do not apply to this passage are None ("not scored") rather than 0, exactly as
    they would be for a parsed answer, so averages are taken over the same items either way.
    """
    headline = {name: 0.0 for name in HEADLINE}
    if not any(bar.get("grouping") for bar in gt["bars"]):
        headline["grouping_exact"] = None
    has_meter_changes = len(ts_changes(gt["bars"])) > 0
    if has_meter_changes:
        headline["meter_false_change"] = None
    else:
        headline["meter_change_f1"] = None
    return headline


def grade(gt: dict, pred: dict | None) -> dict:
    """Score one item. `pred=None` means the answer could not be parsed -> every task scores 0."""
    if pred is None:
        return {"grader_version": GRADER_VERSION, "parse_ok": False, "headline": _failed_headline(gt)}

    tempo = score_tempo(gt["tempo_bpm"], pred.get("tempo_bpm"))
    meter = score_meter(gt, pred)
    hits = score_hits(gt, pred)
    has_meter_changes = meter["change"]["n_gt"] > 0
    headline = {
        "tempo_acc1": tempo["acc1"], "tempo_acc2": tempo["acc2"],
        "meter_time_acc": meter["time_acc"], "meter_seq_exact": meter["sequence_exact"],
        # v0.2: meter-change F1 only on passages that have GT changes; on steady passages we report
        # meter_false_change (1 if the model predicted any time-signature change) instead.
        "meter_change_f1": meter["change"]["f1"] if has_meter_changes else None,
        "meter_false_change": None if has_meter_changes else float(meter["change"]["n_pred"] > 0),
        "downbeat_f1": meter["downbeat"]["f1"],
        "grouping_exact": meter["grouping"]["exact"],
        # v0.3: headline hits metric is macro F1 over kick/snare/cymbal; micro F1 is dominated by the cymbal
        # class (hi-hat 8ths/16ths) and rewards audio-blind hi-hat spam. Micro kept as a diagnostic.
        "hits_macro_f1": hits["primary"]["macro_f1"],
        "hits_micro_f1": hits["primary"]["micro"]["f1"],
        "hits_strict4_micro_f1": hits["strict_4class"]["micro"]["f1"],
    }

    # The overall score: plain average of the main tasks. Meter-change and grouping only take part
    # on passages where they apply (not None).
    parts = [headline["tempo_acc1"], headline["meter_time_acc"], headline["hits_macro_f1"]]
    parts += [headline[name] for name in ("meter_change_f1", "grouping_exact") if headline[name] is not None]
    headline["v0_score"] = sum(parts) / len(parts)
    return {"grader_version": GRADER_VERSION, "parse_ok": True, "headline": headline,
            "tempo": tempo, "meter": meter, "hits": hits}


def aggregate(rows: list[dict]) -> dict:
    """Average the headline metrics per group.

    `rows` is a list of {"condition", "difficulty", "scores": grade(...)}. The result has one entry
    per group key: "<condition>/all", "<condition>/<difficulty>" and "all/all".
    """
    # defaultdict(list): asking for a missing key creates an empty list, so we can append directly.
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[f"{row['condition']}/all"].append(row)
        groups[f"{row['condition']}/{row['difficulty']}"].append(row)
        groups["all/all"].append(row)

    out = {}
    for key, group_rows in sorted(groups.items()):
        averages = {"n": len(group_rows),
                    "parse_ok_rate": sum(row["scores"]["parse_ok"] for row in group_rows) / len(group_rows)}
        for name in HEADLINE:
            # None means "not scored on this item" and is left out of the average.
            values = [row["scores"]["headline"][name] for row in group_rows
                      if row["scores"]["headline"][name] is not None]
            averages[name] = sum(values) / len(values) if values else None
        out[key] = averages
    return out
