import copy
import random

import pytest

from graders.matching import match_events, merge_close, prf
from graders.score import grade
from graders.tempo import score_tempo


def shift_events(pred, dt, cls=None):
    p = copy.deepcopy(pred)
    for e in p["events"]:
        if cls is None or e["instrument"] == cls:
            e["time"] = round(e["time"] + dt, 6)
    return p


def test_gt_against_itself_is_perfect(gts, pred_of):
    for pid, gt in gts.items():
        s = grade(gt, pred_of(gt))
        hl = s["headline"]
        assert hl["meter_false_change"] in (None, 0.0)
        for k, v in hl.items():
            if v is not None and k != "meter_false_change":
                assert v == pytest.approx(1.0), (pid, k, v)
        assert s["hits"]["primary"]["timing"]["mean_abs_ms"] == pytest.approx(0.0)


def test_change_points_only_representation_is_equivalent(gts, pred_of):
    from graders.meter import segments
    for gt in gts.values():
        p = pred_of(gt)
        p["bars"] = [{"start": s["start"], "time_signature": s["time_signature"],
                      "grouping": list(s["grouping"]) if s["grouping"] else None} for s in segments(gt["bars"])]
        hl = grade(gt, p)["headline"]
        assert hl["v0_score"] == pytest.approx(1.0) and hl["downbeat_f1"] == pytest.approx(1.0), gt["passage_id"]


def test_parse_failure_scores_zero(gts):
    s = grade(gts["p04_78_322"], None)
    assert not s["parse_ok"] and s["headline"]["v0_score"] == 0 and s["headline"]["grouping_exact"] == 0
    assert grade(gts["p01_44_basic"], None)["headline"]["grouping_exact"] is None


# --- tempo -----------------------------------------------------------------------------
@pytest.mark.parametrize("pred,acc1,acc2,factor", [
    (120, 1, 1, 1.0), (122.3, 1, 1, 1.0), (123, 0, 0, None), (240, 0, 1, 2), (60, 0, 1, 0.5),
    (180, 0, 1, 1.5), (80, 0, 1, 2 / 3), (360, 0, 1, 3), (100, 0, 0, None)])
def test_tempo_octave_handling(pred, acc1, acc2, factor):
    t = score_tempo(120, pred)
    assert (t["acc1"], t["acc2"]) == (acc1, acc2)
    assert t["metrical_factor"] == (pytest.approx(factor) if factor else None)


def test_tempo_errors_reported():
    t = score_tempo(150, 147)
    assert t["abs_err"] == pytest.approx(3) and t["rel_err"] == pytest.approx(0.02) and t["acc1"] == 1


# --- hits ------------------------------------------------------------------------------
def test_onset_tolerance_boundary(gts, pred_of):
    gt = gts["p01_44_basic"]
    assert grade(gt, shift_events(pred_of(gt), 0.045))["headline"]["hits_micro_f1"] == pytest.approx(1.0)
    assert grade(gt, shift_events(pred_of(gt), -0.049))["headline"]["hits_micro_f1"] == pytest.approx(1.0)
    # 8th notes at 120 BPM are 250 ms apart, so a 60 ms shift matches nothing
    assert grade(gt, shift_events(pred_of(gt), 0.06))["headline"]["hits_micro_f1"] == 0.0



def test_hihat_spam_is_not_rewarded(gts):
    """Grader v0.3: an audio-blind hi-hat every 100 ms games pooled micro F1 but not the macro headline."""
    from benchmark.normalize import normalize
    from models.base import Item
    from models.baselines import HihatSpamAdapter
    micro, macro = [], []
    for pid, gt in gts.items():
        raw = HihatSpamAdapter().predict(Item(pid, "isolated_drums", gt["difficulty"], None, None, gt["duration_s"], "")).raw_response
        hl = grade(gt, normalize(raw)[0])["headline"]
        micro.append(hl["hits_micro_f1"]); macro.append(hl["hits_macro_f1"])
    assert sum(micro) / len(micro) > 0.45 and sum(macro) / len(macro) < 0.25

def test_dropping_half_the_kicks(gts, pred_of):
    gt = gts["p03_58"]
    p = pred_of(gt)
    kicks = [i for i, e in enumerate(p["events"]) if e["instrument"] == "kick"]
    drop = set(kicks[::2])
    p["events"] = [e for i, e in enumerate(p["events"]) if i not in drop]
    k = grade(gt, p)["hits"]["primary"]["per_class"]["kick"]
    n = len(kicks)
    assert k["precision"] == 1.0 and k["recall"] == pytest.approx((n - len(drop)) / n)
    assert grade(gt, p)["hits"]["primary"]["per_class"]["snare"]["f1"] == 1.0


def test_extra_false_positives(gts, pred_of):
    gt = gts["p01_44_basic"]
    p = pred_of(gt)
    n_snare = sum(e["instrument"] == "snare" for e in gt["events"])
    p["events"] += [{"time": e["time"] + 0.125, "instrument": "snare"} for e in gt["events"] if e["instrument"] == "snare"]
    s = grade(gt, p)["hits"]["primary"]["per_class"]["snare"]
    assert s["recall"] == 1.0 and s["precision"] == pytest.approx(0.5) and s["fp"] == n_snare


def test_hihat_cymbal_mapping(gts, pred_of):
    gt = gts["p07_98"]  # has both hi-hat and ride/crash
    p = pred_of(gt)
    for e in p["events"]:
        if e["instrument"] == "hihat":
            e["instrument"] = "cymbal"
    s = grade(gt, p)
    assert s["headline"]["hits_micro_f1"] == pytest.approx(1.0)      # primary: merged class
    assert s["headline"]["hits_strict4_micro_f1"] < 1.0              # diagnostic: separated


def test_duplicates_merge_and_toms_ignored(gts, pred_of):
    gt = gts["p08_118"]  # contains a tom fill
    p = pred_of(gt)
    p["events"] += [{"time": e["time"] + 0.01, "instrument": e["instrument"]} for e in p["events"]]
    p["events"] = [e for e in p["events"] if e["instrument"] != "tom"] + [{"time": 1.0, "instrument": "tom"}]
    assert grade(gt, p)["headline"]["hits_micro_f1"] == pytest.approx(1.0)


def test_matching_parity_with_mir_eval():
    mir_eval = pytest.importorskip("mir_eval")
    rng = random.Random(0)
    for _ in range(200):
        ref = sorted(rng.uniform(0, 5) for _ in range(rng.randint(0, 30)))
        est = sorted(rng.uniform(0, 5) for _ in range(rng.randint(0, 30)))
        ours = match_events(ref, est, 0.05)
        theirs = mir_eval.util.match_events(ref, est, 0.05) if ref and est else []
        assert len(ours) == len(theirs)
        assert all(abs(ref[i] - est[j]) <= 0.05 + 1e-9 for i, j in ours)
        assert len({i for i, _ in ours}) == len(ours) == len({j for _, j in ours})


def test_prf_conventions_and_merge():
    assert prf(0, 0, 0)["f1"] == 1.0
    assert prf(0, 3, 0)["f1"] == 0.0 and prf(3, 0, 0)["f1"] == 0.0
    assert merge_close([0.0, 0.01, 0.02, 0.2], 0.03) == [0.0, 0.2]


# --- meter -----------------------------------------------------------------------------
def test_wrong_grouping(gts, pred_of):
    gt = gts["p04_78_322"]  # 3+2+2
    p = pred_of(gt)
    for b in p["bars"]:
        b["grouping"] = [2, 2, 3]
    s = grade(gt, p)
    assert s["headline"]["grouping_exact"] == 0.0
    assert s["meter"]["grouping"]["edit_distance"] == pytest.approx(2 / 3)
    assert s["headline"]["meter_time_acc"] == pytest.approx(1.0)  # meter itself still right
    p["bars"] = [{"start": 0.0, "time_signature": "7/8", "grouping": None}]
    assert grade(gt, p)["meter"]["grouping"]["edit_distance"] == pytest.approx(1.0)


def test_missed_meter_changes(gts, pred_of):
    gt = gts["p06_alt_78_44"]
    p = pred_of(gt)
    p["bars"] = [{"start": 0.0, "time_signature": "7/8", "grouping": [3, 2, 2]}]
    s = grade(gt, p)
    seven = sum(1.75 for b in gt["bars"] if b["time_signature"] == "7/8")
    assert s["headline"]["meter_time_acc"] == pytest.approx(seven / gt["music_end_s"], abs=0.002)
    assert s["headline"]["meter_change_f1"] == 0.0 and s["headline"]["meter_seq_exact"] == 0.0
    assert s["meter"]["change"]["n_gt"] == 9


def test_spurious_meter_change_on_steady_passage(gts, pred_of):
    gt = gts["p03_58"]
    p = pred_of(gt)
    p["bars"] = [{"start": 0.0, "time_signature": "5/8", "grouping": [3, 2]},
                 {"start": 8.0, "time_signature": "6/8", "grouping": [3, 3]}]
    hl = grade(gt, p)["headline"]
    assert hl["meter_change_f1"] is None and hl["meter_false_change"] == 1.0 and hl["meter_seq_exact"] == 0.0
    assert hl["meter_time_acc"] == pytest.approx(8 / 15, abs=0.002)


def test_meter_change_boundary_tolerance(gts, pred_of):
    gt = gts["p10_prog_changes"]
    for dt, expect in ((0.08, 1.0), (-0.09, 1.0), (0.15, 0.0)):
        p = pred_of(gt)
        for b in p["bars"][1:]:
            b["start"] = round(b["start"] + dt, 6)
        assert grade(gt, p)["headline"]["meter_change_f1"] == pytest.approx(expect), dt


def test_bar_length_equivalence_and_downbeats(gts, pred_of):
    gt = gts["p04_78_322"]
    p = pred_of(gt)
    p["bars"] = [{"start": 0.0, "time_signature": "14/16", "grouping": None}]
    m = grade(gt, p)["meter"]
    assert m["time_acc"] == 0.0 and m["bar_length_acc"] == pytest.approx(1.0)
    assert m["downbeat"]["f1"] == pytest.approx(1.0)  # same bar length -> same bar lines
    p["bars"] = [{"start": 0.84, "time_signature": "7/8", "grouping": [3, 2, 2]}]  # half-bar phase error
    m = grade(gt, p)["meter"]
    assert m["downbeat"]["precision"] == 0.0


def test_meter_change_only_scored_on_change_passages(gts, pred_of):
    steady = grade(gts["p01_44_basic"], pred_of(gts["p01_44_basic"]))["headline"]
    assert steady["meter_change_f1"] is None and steady["meter_false_change"] == 0.0
    ch = grade(gts["p06_alt_78_44"], pred_of(gts["p06_alt_78_44"]))["headline"]
    assert ch["meter_change_f1"] == 1.0 and ch["meter_false_change"] is None
    assert grade(gts["p01_44_basic"], None)["headline"]["meter_change_f1"] is None
    assert grade(gts["p10_prog_changes"], None)["headline"]["meter_change_f1"] == 0.0
