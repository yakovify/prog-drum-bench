"""Tests for isolated agent-harness bundle export, anti-leakage audit, demapping, and track separation."""
from __future__ import annotations

import json

import pytest

from benchmark import harness, repeats
from benchmark.paths import PASSAGES_DIR
from benchmark.runner import load_items, run
from models.registry import make_adapter
from benchmark.charts import collect_chart_data, render_svg

needs_audio = pytest.mark.skipif(
    not (PASSAGES_DIR / "p01_44_basic" / "isolated_drums.wav").exists(),
    reason="WAVs not rendered",
)


@needs_audio
def test_export_bundle_blind_zero_leakage(tmp_path):
    bundle = tmp_path / "bundle"
    mapping_path = tmp_path / "private_mapping.json"

    mapping = harness.export_bundle(bundle, mapping_path, seed=42, blind=True, modality="pure_dsp")

    assert mapping_path.exists()
    assert len(mapping["clips"]) == 20
    assert sorted(p.name for p in (bundle / "audio").glob("*.wav")) == [f"clip_{i:02d}.wav" for i in range(1, 21)]
    assert (bundle / "PROMPT.txt").exists()
    assert (bundle / "TASK.md").exists()
    assert (bundle / "model_output.schema.json").exists()
    assert (bundle / "predictions").is_dir() and not list((bundle / "predictions").iterdir())

    # Audit passes cleanly
    assert harness.audit_bundle(bundle, blind=True) == []

    # Exported schema has no benchmark identifier leaks
    schema_txt = (bundle / "model_output.schema.json").read_text().lower()
    assert "progdrumbench" not in schema_txt
    assert "schema_version" not in schema_txt

    # Every clip maps cleanly to a unique (passage_id, condition)
    pairs = {(c["passage_id"], c["condition"]) for c in mapping["clips"]}
    assert len(pairs) == 20


@needs_audio
def test_export_rejects_mapping_inside_bundle(tmp_path):
    bundle = tmp_path / "bundle"
    with pytest.raises(ValueError, match="strictly outside"):
        harness.export_bundle(bundle, bundle / "mapping.json")


@needs_audio
def test_audit_detects_leakage(tmp_path):
    bundle = tmp_path / "bundle"
    mapping_path = tmp_path / "mapping.json"
    harness.export_bundle(bundle, mapping_path, seed=7, blind=True)

    # Dropping a ground-truth file triggers leakage detection
    (bundle / "gt.json").write_text("{}")
    violations = harness.audit_bundle(bundle, blind=True)
    assert any("gt.json" in v for v in violations)
    (bundle / "gt.json").unlink()

    # Dropping a passage ID inside a text file triggers leakage detection
    (bundle / "notes.txt").write_text("looks like p04_78_322 to me")
    violations = harness.audit_bundle(bundle, blind=True)
    assert any("p04_78_322" in v for v in violations)
    (bundle / "notes.txt").unlink()

    # An answer that is a link out of the bundle is reported, also after the run
    (bundle / "predictions" / "clip_01.json").symlink_to(mapping_path)
    assert harness.audit_bundle(bundle, blind=True, allow_predictions=True) == [
        "symbolic link present: predictions/clip_01.json"]


@needs_audio
def test_import_score_and_separate_harness_track(tmp_path):
    bundle = tmp_path / "bundle"
    mapping_path = tmp_path / "mapping.json"
    mapping = harness.export_bundle(bundle, mapping_path, seed=99, blind=True, modality="pure_dsp")

    # Simulate valid predictions written by an isolated agent
    pred = {
        "tempo_bpm": 120,
        "bars": [{"start": 0.0, "time_signature": "4/4", "grouping": None}],
        "events": [{"time": 0.0, "instrument": "kick"}],
    }
    for clip in mapping["clips"]:
        (bundle / "predictions" / f"{clip['clip']}.json").write_text(json.dumps(pred))

    # Create two distinct harness runs + one baseline in an isolated results dir
    res_dir = tmp_path / "results"
    items = load_items()

    for agent, model, wall_s in (("codex", "gpt-test", 120.5), ("antigravity", "gemini-test", 95.0)):
        demapped = tmp_path / f"demapped_{agent}"
        info = harness.import_predictions(
            bundle / "predictions",
            mapping_path,
            demapped,
            meta={"agent": agent, "model": model, "modality": "pure_dsp", "wall_clock_s": wall_s},
        )
        assert info["coverage"]["present"] == 20
        assert info["coverage"]["missing"] == []
        label = f"harness_{agent}_{model}_pure_dsp"
        out = run(make_adapter("file", pred_dir=demapped, label=label), items, res_dir / label)
        run_meta = json.loads((out / "run.json").read_text())
        assert run_meta["adapter"]["track"] == "agent_harness"
        assert run_meta["adapter"]["harness"]["agent"] == agent

    run(make_adapter("constant"), items, res_dir / "constant")

    # repeats keeps the two harnesses distinct (never collapsed into "file") and separates them in Markdown
    groups = repeats.collect(res_dir)
    assert set(groups) == {
        "constant",
        "harness_codex_gpt-test_pure_dsp",
        "harness_antigravity_gemini-test_pure_dsp",
    }
    summary = repeats.summarize(groups)
    assert summary["constant"]["track"] == "baseline"
    assert summary["harness_codex_gpt-test_pure_dsp"]["track"] == "agent_harness"
    assert summary["harness_antigravity_gemini-test_pure_dsp"]["track"] == "agent_harness"

    md = repeats.to_markdown(summary)
    assert "## Agent-harness track (isolated DSP / tool-assisted)" in md
    main_section, harness_section = md.split("## Agent-harness track (isolated DSP / tool-assisted)")
    assert "constant" in main_section
    assert "harness_codex_gpt-test_pure_dsp" not in main_section
    assert "harness_codex_gpt-test_pure_dsp" in harness_section
    assert "harness_antigravity_gemini-test_pure_dsp" in harness_section

    # charts.py puts harnesses in data["harnesses"] and keeps data["models"] strictly native audio
    chart_data = collect_chart_data(res_dir)
    assert chart_data["models"] == []
    assert "constant" in chart_data["baselines"]
    assert len(chart_data["harnesses"]) == 2
    svg = render_svg(chart_data, "cost", condition="full_mix")
    assert "harness_codex" not in svg
