"""Check the rendered audio files against the ground truth, to catch a broken render early.

Checks for every (passage, condition):
* the file exists, is mono 44.1 kHz and as long as the ground truth says (within 1 sample)
* it is not silent: peak above -3 dBFS, average level of the music above -40 dBFS
* its content still matches the SHA-256 fingerprint pinned in the manifest

Extra checks for isolated_drums only - do the hits in the audio sit where the ground truth says?
* the very first hit starts within 5 ms of its true time, with silence before it
* at least 80 % of the true hit times have a detected onset within 30 ms, and the typical
  (median) offset is below 15 ms

Vocabulary: an "onset" is the moment a sound starts. dBFS is loudness relative to the loudest
value a file can hold: 0 dBFS is the maximum and more negative means quieter. `y` is the audio
as an array of samples, `sr` the sample rate (samples per second).
"""
from __future__ import annotations

import json
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

from .generate import CONDITIONS, sha256_file
from .paths import DATASET_DIR, MANIFEST_PATH

ALIGN_TOL_S = 0.03                # a detected onset within 30 ms of a true hit counts as found
ALIGN_MIN_HIT_RATE = 0.8          # dense fills / flams merge in the onset detector
ALIGN_MAX_MEDIAN_OFFSET = 0.015   # librosa spectral-flux onsets lag true attacks by ~6-9 ms
FIRST_ARRIVAL_MAX_S = 0.005       # sample-level: first hit must start within 5 ms of its GT time


def _onsets(y: np.ndarray, sr: int) -> np.ndarray:
    """Times (seconds) where librosa hears a sound starting."""
    return librosa.onset.onset_detect(y=y, sr=sr, hop_length=128, backtrack=False, units="time",
                                      delta=0.05, wait=2)


def _db(amplitude: float) -> float:
    """Amplitude (0..1) -> decibels. The tiny 1e-12 avoids log(0) for pure silence."""
    return 20 * np.log10(amplitude + 1e-12)


def _check_basics(row: dict, y: np.ndarray, sr: int, wav: Path, gt: dict, pinned_sha256: str | None) -> None:
    """Format, length, loudness and fingerprint. Adds measurements and problems to `row`."""
    row["duration_s"] = round(len(y) / sr, 4)
    row["gt_duration_s"] = gt["duration_s"]
    channels = sf.info(wav).channels
    if channels != 1 or sr != 44100:
        row["problems"].append(f"format {channels}ch {sr}Hz")
    if abs(len(y) - gt["duration_s"] * sr) > 1:
        row["problems"].append("duration mismatch")

    music = y[: int(gt["music_end_s"] * sr)]  # the audio without the silent tail
    peak_db = _db(np.max(np.abs(y)))
    rms_db = _db(np.sqrt(np.mean(music ** 2)))  # RMS = the average level
    row["peak_dbfs"], row["rms_dbfs"] = round(peak_db, 2), round(rms_db, 2)
    if peak_db < -3 or rms_db < -40:
        row["problems"].append("too quiet / silent")
    if pinned_sha256 and pinned_sha256 != sha256_file(wav):
        row["problems"].append("wav sha256 differs from manifest")


def _check_alignment(row: dict, y: np.ndarray, sr: int, gt: dict) -> None:
    """Do the drum hits in the audio sit at the ground-truth times? (isolated drums only)"""
    # True hit times, with hits closer than 30 ms merged: the detector hears those as one.
    times = sorted({event["time"] for event in gt["events"]})
    hit_times = [t for i, t in enumerate(times) if i == 0 or t - times[i - 1] > ALIGN_TOL_S]

    # 1) The first hit, checked on the raw samples: where does the sound rise above 5 % of its
    #    maximum, and is there silence before it?
    first_time = hit_times[0]
    segment = np.abs(y[int(first_time * sr): int((first_time + 0.05) * sr)])
    arrival_s = (np.argmax(segment > 0.05 * segment.max()) / sr) if segment.size else 1.0
    level_before = np.abs(y[: int(first_time * sr)]).max() if first_time > 0 else 0.0
    row["first_hit_arrival_ms"] = round(1000 * arrival_s, 2)
    if arrival_s > FIRST_ARRIVAL_MAX_S or level_before > 0.01:
        row["problems"].append("first hit not aligned with GT")

    # 2) Every hit: take the nearest detected onset and note how far off it is.
    detected = _onsets(y.astype(np.float32), sr)
    offsets = []  # detected time minus true time, for every hit that was found
    for t in hit_times:
        if len(detected) == 0:
            break
        nearest = detected[np.argmin(np.abs(detected - t))]
        if abs(nearest - t) <= ALIGN_TOL_S:
            offsets.append(nearest - t)
    row["align_hit_rate"] = round(len(offsets) / len(hit_times), 3)
    row["align_median_offset_ms"] = round(1000 * float(np.median(offsets)), 1) if offsets else None
    too_few_found = row["align_hit_rate"] < ALIGN_MIN_HIT_RATE
    too_far_off = bool(offsets) and abs(np.median(offsets)) > ALIGN_MAX_MEDIAN_OFFSET
    if too_few_found or too_far_off:
        row["problems"].append("GT/audio alignment check failed")


def verify_all() -> tuple[bool, list[dict]]:
    """Check every audio file. Returns (everything ok?, one report row per file).

    A row is {"item": "<passage>/<condition>", "problems": [...], plus the measurements}.
    An empty "problems" list means the file is fine.
    """
    manifest = json.loads(MANIFEST_PATH.read_text())
    rows = []
    for entry in manifest["passages"]:
        gt = json.loads((DATASET_DIR / entry["gt"]).read_text())
        for condition in CONDITIONS:
            files = entry["conditions"][condition]
            wav = DATASET_DIR / files["wav"]
            row = {"item": f"{entry['passage_id']}/{condition}", "problems": []}
            rows.append(row)
            if not wav.exists():
                row["problems"].append("missing wav")
                continue
            y, sr = sf.read(wav, dtype="float64")
            _check_basics(row, y, sr, wav, gt, files.get("wav_sha256"))
            if condition == "isolated_drums":
                _check_alignment(row, y, sr, gt)
    all_ok = not any(row["problems"] for row in rows)
    return all_ok, rows
