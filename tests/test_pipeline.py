import json
import os

import pytest

from benchmark.paths import MANIFEST_PATH, PASSAGES_DIR

needs_audio = pytest.mark.skipif(not (PASSAGES_DIR / "p01_44_basic" / "isolated_drums.wav").exists(),
                                 reason="WAVs not rendered (run `python -m benchmark.cli build`)")


@needs_audio
def test_end_to_end_oracle_and_baselines(tmp_path):
    from benchmark.runner import load_items, run, regrade
    from models.registry import make_adapter
    items = load_items(["p01_44_basic", "p05_78_223"])
    out = run(make_adapter("oracle"), items, tmp_path / "oracle")
    summ = json.loads((out / "summary.json").read_text())
    assert summ["aggregate"]["all/all"]["v0_score"] == pytest.approx(1.0)
    d = out / "items" / "p05_78_223__full_mix"
    for f in ("prompt.txt", "raw_response.txt", "prediction.json", "meta.json", "scores.json"):
        assert (d / f).exists()
    meta = json.loads((d / "meta.json").read_text())
    assert meta["prompt_sha256"] and meta["audio_sha256"] and meta["date_utc"]
    regrade(out)
    for name in ("constant", "onset"):
        o = run(make_adapter(name), items[:2], tmp_path / name)
        a = json.loads((o / "summary.json").read_text())["aggregate"]["all/all"]
        assert a["parse_ok_rate"] == 1.0 and 0 <= a["v0_score"] < 1.0


def test_openai_adapter_fails_clearly_without_key(monkeypatch):
    from benchmark.cli import main
    from models.openai_audio import MissingAPIKey, OpenAIAudioAdapter
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(MissingAPIKey, match="OPENAI_API_KEY"):
        OpenAIAudioAdapter()
    if MANIFEST_PATH.exists():
        assert main(["run", "--model", "openai", "--limit", "1"]) == 2


@needs_audio
def test_openai_adapter_request_shape(monkeypatch):
    """Exercise predict() against a fake client (no network)."""
    from types import SimpleNamespace
    from benchmark.runner import load_items
    from models.openai_audio import OpenAIAudioAdapter
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    ad = OpenAIAudioAdapter(model="gpt-audio-1.5")
    seen = {}

    def create(**kw):
        seen.update(kw)
        msg = SimpleNamespace(content='{"tempo_bpm": 120, "bars": [{"start": 0, "time_signature": "4/4"}], "events": []}', audio=None)
        return SimpleNamespace(id="r1", created=0, model="gpt-audio-1.5-2026-01-01", system_fingerprint=None,
                               choices=[SimpleNamespace(message=msg, finish_reason="stop")], usage=None)
    ad.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    item = load_items(["p01_44_basic"], ["isolated_drums"])[0]
    res = ad.predict(item)
    parts = seen["messages"][0]["content"]
    assert parts[0]["type"] == "text" and parts[1]["type"] == "input_audio" and parts[1]["input_audio"]["format"] == "wav"
    assert seen["modalities"] == ["text"] and seen["store"] is False
    assert res.model_version == "gpt-audio-1.5-2026-01-01" and "base64 omitted" in res.request["messages"]
    assert os.environ["OPENAI_API_KEY"] == "sk-test"


def test_render_refuses_silent_repin(tmp_path, monkeypatch):
    import benchmark.render as r
    man = tmp_path / "manifest.json"
    man.write_text(MANIFEST_PATH.read_text())
    before = man.read_text()
    monkeypatch.setattr(r, "MANIFEST_PATH", man)
    monkeypatch.setattr(r, "fluidsynth_cmd", lambda: ("true", None))
    monkeypatch.setattr(r, "render_midi", lambda *a: None)
    monkeypatch.setattr(r, "sha256_file", lambda _p: "different")
    with pytest.raises(RuntimeError, match="--repin"):
        r.render_all(["p01_44_basic"])
    assert man.read_text() == before  # pins untouched
    r.render_all(["p01_44_basic"], repin=True)
    p01 = next(e for e in json.loads(man.read_text())["passages"] if e["passage_id"] == "p01_44_basic")
    assert {c["wav_sha256"] for c in p01["conditions"].values()} == {"different"}


@needs_audio
def test_bench_versions_are_recorded_and_never_mixed(tmp_path, monkeypatch):
    """A second version (new prompt, one condition) runs, is recorded, and repeats keeps it apart from v0."""
    from benchmark import repeats, versions
    from benchmark.runner import load_items, run
    from models.registry import make_adapter
    v_test = versions.Version("test.prompt", "a different prompt", ("full_mix",))
    monkeypatch.setitem(versions.VERSIONS, "vtest", v_test)
    items = load_items(["p01_44_basic"], version="vtest")
    assert [(i.condition, i.prompt) for i in items] == [("full_mix", "a different prompt")]
    with pytest.raises(ValueError, match="not part of version"):
        load_items(["p01_44_basic"], ["isolated_drums"], version="vtest")
    run(make_adapter("constant"), items, tmp_path / "res" / "new", version="vtest")
    run(make_adapter("constant"), load_items(["p01_44_basic"]), tmp_path / "res" / "old")
    new = json.loads((tmp_path / "res" / "new" / "run.json").read_text())
    assert new["bench_version"] == "vtest" and new["prompt_sha256"] == v_test.prompt_sha256
    assert (tmp_path / "res" / "new" / "prompt.txt").read_text() == "a different prompt"
    summary = repeats.summarize(repeats.collect(tmp_path / "res"))
    assert set(summary) == {"constant", "constant @vtest"}
    assert set(summary["constant @vtest"]["stats"]) == {"full_mix"}


@needs_audio
def test_repeats_skips_runs_with_crashed_items(tmp_path):
    from benchmark import repeats
    from benchmark.runner import load_items, run
    from models.base import Adapter
    from models.registry import make_adapter
    items = load_items(["p01_44_basic"])
    run(make_adapter("constant"), items, tmp_path / "ok")
    run(Adapter(), items, tmp_path / "crashed")  # base predict() raises: every item is saved with error.txt
    assert set(repeats.collect(tmp_path)) == {"constant"}
