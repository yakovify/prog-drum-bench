"""Tests for CursorBench-style static SVG chart generation."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from viewer.build_charts import METRICS, build_all, collect_chart_data, parse_config_label, render_svg


def test_parse_config_label():
    assert parse_config_label("google/gemini-4-carbon [effort=low]") == ("google/gemini-4-carbon", "low")
    assert parse_config_label("google/gemini-2.5-pro [think=1024]") == ("google/gemini-2.5-pro", "think=1024")
    assert parse_config_label("openai/gpt-6.3-astra") == ("openai/gpt-6.3-astra", "default")


def test_build_all_writes_valid_svgs(tmp_path):
    data = collect_chart_data()
    assert data["models"], "expected at least one recorded model run"
    assert "onset" in data["baselines"]
    assert "constant" in data["baselines"]

    paths = build_all(out_dir=tmp_path)
    assert len(paths) == len(METRICS)
    for path in paths:
        assert path.exists()
        root = ET.fromstring(path.read_text())
        assert root.tag.endswith("svg")
        text = path.read_text()
        assert "ProgDrumBench v0 score" in text
        assert "onset signal baseline" in text


def test_render_svg_supports_both_conditions():
    data = collect_chart_data()
    for cond in ("full_mix", "isolated_drums"):
        svg = render_svg(data, "cost", condition=cond)
        ET.fromstring(svg)
        assert ("full mix" if cond == "full_mix" else "isolated drums") in svg
