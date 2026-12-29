"""Tests for the results website build. Audio is skipped except for one clip, to keep the suite fast."""
from __future__ import annotations

import importlib.util
import json
import re

import pytest
import soundfile as sf

from benchmark.paths import DATASET_DIR, RESULTS_DIR
from benchmark.repeats import collect

from .conftest import ROOT

# site/ is a folder of web files, not a Python package (and `site` is a standard library module).
_spec = importlib.util.spec_from_file_location("build_site", ROOT / "site" / "build_site.py")
build_site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_site)


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site") / "out"
    build_site.build(out, audio=False)
    return out


def _page_data(site):
    page = (site / "index.html").read_text(encoding="utf-8")
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S)[1])


def test_page_lists_every_recorded_run(site):
    listed = {run["id"] for model in _page_data(site)["models"] for run in model["runs"]}
    assert listed == {run_dir.name for run_dirs in collect().values() for run_dir in run_dirs}
    assert all((RESULTS_DIR / run_id).is_dir() for run_id in listed)


def test_page_is_complete_and_does_not_give_away_answers(site):
    page = (site / "index.html").read_text(encoding="utf-8")
    assert "{{" not in page, "a placeholder was not filled in"
    assert "public release under the MIT license" in page, "the SPEC changelog is missing"
    for entry in json.loads((DATASET_DIR / "manifest.json").read_text())["passages"]:
        assert entry["passage_id"] not in page
    for name in re.findall(r'(?:href|src)="([^":#?]+\.[a-z0-9]+)(?:\?[^"]*)?"', page):
        assert (site / name).is_file(), f"{name} is linked but was not built"


def test_hit_marks_agree_with_the_grader(site):
    """The share of marked hits in the answers must reproduce the hits score saved with each run."""
    answers = json.loads((site / "answers" / "4.json").read_text(encoding="utf-8"))
    for run_answers in answers["answers"]["full_mix"].values():
        for answer in run_answers:
            if "hits" not in answer:
                continue
            f1 = [2 * sum(ok for _, ok in row) / (len(row) + len(truth))
                  for row, truth in zip(answer["hits"], answers["hits"], strict=True)]
            assert sum(f1) / 3 == pytest.approx(answer["scores"]["hits_macro_f1"], abs=1e-3)


def test_audio_is_small_and_keeps_its_length(tmp_path):
    wav = DATASET_DIR / "passages" / "p01_44_basic" / "full_mix.wav"
    build_site.write_mp3(wav, tmp_path / "a.mp3")
    assert (tmp_path / "a.mp3").stat().st_size < 200_000
    assert sf.info(tmp_path / "a.mp3").duration == pytest.approx(sf.info(wav).duration, abs=0.1)


def test_build_refuses_to_replace_an_unrelated_folder(tmp_path):
    (tmp_path / "keep.txt").write_text("mine")
    with pytest.raises(SystemExit):
        build_site.build(tmp_path, audio=False)
    assert (tmp_path / "keep.txt").exists()
