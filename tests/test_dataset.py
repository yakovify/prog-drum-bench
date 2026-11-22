import json

import jsonschema
import mido

from benchmark.generate import build_midi, generate, ground_truth
from benchmark.passages import GM_TO_CLASS, build_passages
from benchmark.paths import SCHEMA_DIR

EXPECTED = {
    "p01_44_basic": ("normal", ["4/4"]),
    "p02_68": ("normal", ["6/8"]),
    "p03_58": ("prog", ["5/8"]),
    "p04_78_322": ("prog", ["7/8"]),
    "p05_78_223": ("prog", ["7/8"]),
    "p06_alt_78_44": ("prog", ["7/8", "4/4"]),
    "p07_98": ("prog", ["9/8"]),
    "p08_118": ("nightmare", ["11/8"]),
    "p09_1516": ("nightmare", ["15/16"]),
    "p10_prog_changes": ("nightmare", ["4/4", "7/8", "5/8", "15/16", "9/8"]),
}


def test_ten_passages_match_starter_list(gts):
    assert set(gts) == set(EXPECTED)
    for pid, (diff, meters) in EXPECTED.items():
        gt = gts[pid]
        assert gt["difficulty"] == diff
        assert list(dict.fromkeys(b["time_signature"] for b in gt["bars"])) == meters
    assert gts["p04_78_322"]["bars"][0]["grouping"] == [3, 2, 2]
    assert gts["p05_78_223"]["bars"][0]["grouping"] == [2, 2, 3]


def test_gt_valid_against_schema(gts):
    schema = json.loads((SCHEMA_DIR / "ground_truth.schema.json").read_text())
    for gt in gts.values():
        jsonschema.validate(gt, schema)
        for b in gt["bars"]:
            if b["grouping"]:
                assert sum(b["grouping"]) == int(b["time_signature"].split("/")[0])
        assert all(0 <= e["time"] < gt["music_end_s"] for e in gt["events"])
        assert 10 < gt["duration_s"] <= 25


def test_generation_is_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    generate(a); generate(b)
    for f in sorted(a.rglob("*")):
        if f.is_file():
            assert f.read_bytes() == (b / f.relative_to(a)).read_bytes(), f


def test_midi_roundtrip_matches_gt(tmp_path):
    for p in build_passages():
        gt = ground_truth(p)
        for cond in ("isolated_drums", "full_mix"):
            path = tmp_path / f"{p.id}_{cond}.mid"
            build_midi(p, cond).save(path)
            mf = mido.MidiFile(path)
            t, hits = 0.0, []
            for msg in mf:  # mido applies tempo when iterating -> seconds
                t += msg.time
                if msg.type == "note_on" and msg.velocity > 0 and msg.channel == 9:
                    hits.append((round(t, 6), GM_TO_CLASS[msg.note]))
            exp = [(e["time"], e["instrument"]) for e in gt["events"]]
            assert sorted(hits) == sorted(exp), p.id
            assert abs(mf.length - gt["music_end_s"]) < 0.5
