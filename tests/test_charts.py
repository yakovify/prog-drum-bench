"""Tests for CursorBench-style static SVG chart generation."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from viewer.build_charts import METRICS, collect_chart_data, parse_config_label, render_svg


def test_parse_config_label():
    assert parse_config_label("google/gemini-4-carbon [effort=low]") == ("google/gemini-4-carbon", "low")
    assert parse_config_label("google/gemini-2.5-pro [think=1024]") == ("google/gemini-2.5-pro", "think=1024")
    assert parse_config_label("openai/gpt-6.3-astra") == ("openai/gpt-6.3-astra", "default")


def test_render_svg_draws_every_metric():
    data = collect_chart_data()
    assert data["models"], "expected at least one recorded model run"
    assert "onset" in data["baselines"]
    assert "constant" in data["baselines"]
    for metric in METRICS:
        svg = render_svg(data, metric)
        assert ET.fromstring(svg).tag.endswith("svg")
        assert "ProgDrumBench v0 score" in svg
        assert "onset signal baseline" in svg


def test_axis_grows_to_fit_a_better_model():
    data = collect_chart_data()
    best = data["models"][0]
    best["scores"]["isolated_drums"] = {"mean": 0.93, "sd": 0.02}
    root = ET.fromstring(render_svg(data, "cost", "isolated_drums"))
    assert all(0 < float(dot.get("cy")) < 520 for dot in root.iter("{http://www.w3.org/2000/svg}circle"))
    assert "100%" in [text.text for text in root.iter("{http://www.w3.org/2000/svg}text")]


def test_render_svg_supports_both_conditions():
    data = collect_chart_data()
    for cond in ("full_mix", "isolated_drums"):
        svg = render_svg(data, "cost", condition=cond)
        ET.fromstring(svg)
        assert ("full mix" if cond == "full_mix" else "drums only") in svg
