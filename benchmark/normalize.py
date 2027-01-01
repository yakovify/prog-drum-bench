"""Turn a model's raw text answer into a clean prediction dict (or None if it is unusable).

The clean-up is forgiving about *form* only: code fences around the JSON, alternative key names
("bpm" for "tempo_bpm"), instrument synonyms ("bass drum" for "kick"), numbers written as strings.
It never changes *content*. The result is checked against schema/model_output.schema.json.
See SPEC.md §5.
"""
from __future__ import annotations

import json
import math
import re
from functools import lru_cache

import jsonschema

from .paths import SCHEMA_DIR

# Every accepted spelling of an instrument -> one of the five official names.
INSTRUMENT_SYNONYMS = {
    "kick": "kick", "bass drum": "kick", "bassdrum": "kick", "bd": "kick", "kick drum": "kick", "kd": "kick",
    "snare": "snare", "snare drum": "snare", "sd": "snare", "rimshot": "snare", "side stick": "snare",
    "hihat": "hihat", "hi-hat": "hihat", "hi hat": "hihat", "hh": "hihat", "closed hihat": "hihat",
    "closed hi-hat": "hihat", "open hihat": "hihat", "open hi-hat": "hihat", "pedal hi-hat": "hihat",
    "cymbal": "cymbal", "crash": "cymbal", "crash cymbal": "cymbal", "ride": "cymbal", "ride cymbal": "cymbal",
    "china": "cymbal", "splash": "cymbal", "ride bell": "cymbal",
    "tom": "tom", "toms": "tom", "high tom": "tom", "mid tom": "tom", "low tom": "tom", "floor tom": "tom",
    "rack tom": "tom", "tom-tom": "tom",
}
# Alternative key names -> the official key name, for the top level, a bar entry and an event.
TOP_ALIASES = {"tempo": "tempo_bpm", "bpm": "tempo_bpm"}
BAR_ALIASES = {"start_s": "start", "time": "start", "start_time": "start", "meter": "time_signature",
               "timesig": "time_signature", "ts": "time_signature"}
EVENT_ALIASES = {"time_s": "time", "onset": "time", "t": "time", "drum": "instrument", "class": "instrument"}


@lru_cache(maxsize=1)  # read the schema file once, then reuse it
def _schema() -> dict:
    return json.loads((SCHEMA_DIR / "model_output.schema.json").read_text())


def extract_json(text: str):
    """Find the JSON in a reply. Tries, in order: the whole text, a ```code fence```, the outermost {...}."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for fence in re.finditer(r"```(?:json)?\s*(.*?)```", text, re.S):
        try:
            return json.loads(fence.group(1))
        except json.JSONDecodeError:
            continue
    first_brace, last_brace = text.find("{"), text.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        return json.loads(text[first_brace: last_brace + 1])
    raise ValueError("no JSON object found in response")


def _num(x) -> float:
    """Accept 120, 120.0 or "120" and return a float; anything else (also NaN and Infinity) raises ValueError."""
    if isinstance(x, bool):  # in Python True/False are also ints, so reject them explicitly
        raise ValueError("bool is not a number")
    if not isinstance(x, (int, float, str)):
        raise ValueError(f"not a number: {x!r}")
    try:
        number = float(x)
    except OverflowError:  # an integer with hundreds of digits
        number = math.inf
    if not math.isfinite(number):
        raise ValueError("not a finite number")
    return number


def _alias(d: dict, aliases: dict) -> dict:
    """Lower-case the keys of `d` and rename the known alternative names."""
    return {aliases.get(key.strip().lower(), key.strip().lower()): value for key, value in d.items()}


def _normalize_bar(bar: dict, warnings: list[str]) -> dict:
    """Clean one bar entry. A broken entry raises, which makes the whole answer fail."""
    bar = _alias(bar, BAR_ALIASES)
    time_signature = str(bar["time_signature"]).replace(" ", "")
    grouping = bar.get("grouping")
    if isinstance(grouping, str):  # "3+2+2" or "3, 2, 2" -> [3, 2, 2]
        grouping = [int(x) for x in re.split(r"[+,\s]+", grouping.strip()) if x]
    if grouping is not None:
        grouping = [int(x) for x in grouping]
        numerator = int(time_signature.split("/")[0])
        if not grouping or sum(grouping) != numerator:
            warnings.append(f"grouping {grouping} does not sum to numerator of {time_signature}; set to null")
            grouping = None
    return {"start": _num(bar["start"]), "time_signature": time_signature, "grouping": grouping}


def _normalize_event(event: dict) -> dict | None:
    """Clean one drum hit. Returns None when it must be dropped (unknown instrument or bad time)."""
    event = _alias(event, EVENT_ALIASES)
    instrument = INSTRUMENT_SYNONYMS.get(str(event.get("instrument", "")).strip().lower())
    try:
        time = _num(event["time"])
    except (KeyError, ValueError):
        return None
    if instrument is None or time < 0:
        return None
    return {"time": time, "instrument": instrument}


def normalize(raw_text: str) -> tuple[dict | None, dict]:
    """Return (prediction, report).

    prediction is {"tempo_bpm", "bars", "events"}, or None when the answer is unusable.
    report always has "parse_ok", "errors", "warnings" and "dropped_events" and is saved with the results.
    """
    report = {"parse_ok": False, "errors": [], "warnings": [], "dropped_events": 0}
    try:
        answer = extract_json(raw_text)
        if not isinstance(answer, dict):
            raise ValueError("top-level JSON is not an object")
        answer = _alias(answer, TOP_ALIASES)

        prediction = {"tempo_bpm": _num(answer["tempo_bpm"]), "bars": [], "events": []}
        for bar in answer.get("bars") or []:  # `or []` also covers "bars": null
            prediction["bars"].append(_normalize_bar(bar, report["warnings"]))
        for event in answer.get("events") or []:
            clean_event = _normalize_event(event)
            if clean_event is None:
                report["dropped_events"] += 1
            else:
                prediction["events"].append(clean_event)

        prediction["bars"].sort(key=lambda bar: bar["start"])
        prediction["events"].sort(key=lambda event: (event["time"], event["instrument"]))
        jsonschema.validate(prediction, _schema())
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError, json.JSONDecodeError,
            jsonschema.ValidationError) as error:
        # Any of these means "the answer is not usable": record why and score the item as failed.
        message = error.message if isinstance(error, jsonschema.ValidationError) else str(error)
        report["errors"].append(f"{type(error).__name__}: {message}"[:500])
        return None, report
    report["parse_ok"] = True
    return prediction, report
