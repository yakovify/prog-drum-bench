import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from benchmark.generate import ground_truth  # noqa: E402
from benchmark.passages import build_passages  # noqa: E402


@pytest.fixture(scope="session")
def gts():
    return {p.id: ground_truth(p) for p in build_passages()}


def as_pred(gt: dict) -> dict:
    return copy.deepcopy({"tempo_bpm": gt["tempo_bpm"], "bars": gt["bars"],
                          "events": [{"time": e["time"], "instrument": e["instrument"]} for e in gt["events"]]})


@pytest.fixture
def pred_of():
    return as_pred


def load_json(p):
    return json.loads(Path(p).read_text())
