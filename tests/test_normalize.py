import json

from benchmark.normalize import normalize

GOOD = {"tempo_bpm": 137, "bars": [{"start": 0.0, "time_signature": "7/8", "grouping": [3, 2, 2]}],
        "events": [{"time": 0.0, "instrument": "kick"}, {"time": 0.438, "instrument": "snare"}]}


def test_issue_example_parses():
    pred, rep = normalize(json.dumps(GOOD))
    assert rep["parse_ok"] and pred["tempo_bpm"] == 137.0 and len(pred["events"]) == 2


def test_code_fence_prose_aliases_and_synonyms():
    raw = ("Sure! Here you go:\n```json\n" + json.dumps({
        "BPM": "120", "bars": [{"start_s": 0, "meter": "7/8", "grouping": "2+2+3"}],
        "events": [{"onset": 0.1, "drum": "Bass Drum"}, {"time": 0.2, "instrument": "Hi-Hat"},
                   {"time": 0.3, "instrument": "crash"}, {"time": 0.4, "instrument": "cowbell"}]}) + "\n```")
    pred, rep = normalize(raw)
    assert rep["parse_ok"]
    assert pred["bars"] == [{"start": 0.0, "time_signature": "7/8", "grouping": [2, 2, 3]}]
    assert [e["instrument"] for e in pred["events"]] == ["kick", "hihat", "cymbal"]
    assert rep["dropped_events"] == 1


def test_bad_grouping_becomes_null_with_warning():
    bad = json.loads(json.dumps(GOOD)); bad["bars"][0]["grouping"] = [3, 3]
    pred, rep = normalize(json.dumps(bad))
    assert rep["parse_ok"] and pred["bars"][0]["grouping"] is None and rep["warnings"]


def test_invalid_outputs_fail():
    for raw in ["", "I think it's in 7/8.", "[1,2]", json.dumps({"tempo_bpm": 120}),
                json.dumps({**GOOD, "bars": [{"start": 0, "time_signature": "seven"}]}),
                json.dumps({**GOOD, "tempo_bpm": -5})]:
        pred, rep = normalize(raw)
        assert pred is None and not rep["parse_ok"], raw
