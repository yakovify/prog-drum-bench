"""Tests for the two things the README and the website share: the chart image and docs/RUN_NOTES.md."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from .conftest import ROOT
from .test_site import build_site


def test_readme_chart_is_published_by_the_site_build(tmp_path):
    build_site.build(tmp_path / "out", audio=False)
    image = re.search(r"!\[[^\]]*\]\(([^)]+)\)", (ROOT / "README.md").read_text(encoding="utf-8"))[1]
    assert image.startswith(build_site.SITE_URL)
    chart = (tmp_path / "out" / image.removeprefix(build_site.SITE_URL)).read_text(encoding="utf-8")
    ET.fromstring(chart)
    assert "drums only" in chart


def test_run_notes_are_fully_rendered():
    notes = (ROOT / "docs" / "RUN_NOTES.md").read_text(encoding="utf-8")
    page = build_site.run_notes_html(notes)
    assert page.count("<h3>") == notes.count("\n## ") and page.count("<li>") == notes.count("\n- ")
    assert not re.search(r"\*\*|`|\]\(", page), "Markdown that run_notes_html does not handle"
    for path in re.findall(re.escape(build_site.REPO_URL) + r'([^"#]+)', page):
        assert (ROOT / path).exists(), path
