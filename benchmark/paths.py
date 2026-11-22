"""Where things live: folders of this repository and the external FluidSynth tool.

Every other module imports its paths from here, so a folder only has to be renamed in one place.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the repository folder (this file is ROOT/benchmark/paths.py)
DATASET_DIR = ROOT / "dataset"
PASSAGES_DIR = DATASET_DIR / "passages"       # one folder per passage: MIDI, WAV, gt.json
MANIFEST_PATH = DATASET_DIR / "manifest.json"  # list of all passages with file fingerprints (sha256)
RESULTS_DIR = ROOT / "results"                 # one folder per benchmark run
SCHEMA_DIR = ROOT / "schema"                   # JSON schemas for the ground truth and the model output
TOOLS_DIR = ROOT / ".tools"                    # locally installed FluidSynth + soundfont (not in git)

# The soundfont is the instrument sample library FluidSynth uses to turn MIDI into audio.
# Its fingerprint is pinned so that everyone renders exactly the same sound.
SOUNDFONT = Path(os.environ.get("PDB_SOUNDFONT", TOOLS_DIR / "sf2" / "FluidR3_GM.sf2"))
SOUNDFONT_SHA256 = "74594e8f4250680adf590507a306655a299935343583256f3b722c48a1bc1cb0"
_LOCAL_FS = TOOLS_DIR / "fluidsynth" / "usr" / "bin" / "fluidsynth"
_LOCAL_FS_LIB = TOOLS_DIR / "fluidsynth" / "usr" / "lib" / "x86_64-linux-gnu"


def fluidsynth_cmd() -> tuple[str, dict]:
    """Return (program, environment variables) for running FluidSynth.

    Order of preference: $PDB_FLUIDSYNTH, the copy installed in .tools/, then one found on the system.
    """
    env = dict(os.environ)
    override = os.environ.get("PDB_FLUIDSYNTH")
    if override:
        return override, env
    if _LOCAL_FS.exists():
        env["LD_LIBRARY_PATH"] = f"{_LOCAL_FS_LIB}:{env.get('LD_LIBRARY_PATH', '')}".rstrip(":")
        return str(_LOCAL_FS), env
    system = shutil.which("fluidsynth")
    if system:
        return system, env
    raise FileNotFoundError("fluidsynth not found; run scripts/install_deps.sh")
