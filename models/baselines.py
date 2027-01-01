"""Adapters that are not AI models: simple baselines and pipeline checks.

Baselines give the scores a meaning: a real model should beat "ignore the audio and guess a rock
beat" (constant) and should be compared with classic signal processing (onset).
"""
from __future__ import annotations

import json
from pathlib import Path

import librosa
import numpy as np

from benchmark.paths import PASSAGES_DIR
from benchmark.safe_read import UnsafeFile, check_regular_file, read_text

from .base import Adapter, AdapterResult, Item

# Both audio-blind baselines claim a single 4/4 bar layout starting at time 0.
ONE_44_SECTION = [{"start": 0.0, "time_signature": "4/4", "grouping": None}]


class ConstantAdapter(Adapter):
    """Floor baseline: ignores the audio. 120 BPM, 4/4, basic rock beat for the whole clip."""
    name = "constant"
    VERSION = "constant.v1"
    free = True

    def predict(self, item: Item) -> AdapterResult:
        bpm = 120.0
        beat_s = 0.5            # one quarter note at 120 BPM
        eighth_s = beat_s / 2   # hi-hat plays every eighth note
        events = []
        for i in range(int(item.duration_s / eighth_s)):
            time = round(i * eighth_s, 3)
            events.append({"time": time, "instrument": "hihat"})
            if i % 2 == 0:  # every second eighth note is a beat: kick on 1 and 3, snare on 2 and 4
                beat_in_bar = (i // 2) % 4
                events.append({"time": time, "instrument": "kick" if beat_in_bar in (0, 2) else "snare"})
        answer = {"tempo_bpm": bpm, "bars": ONE_44_SECTION, "events": events}
        return AdapterResult(json.dumps(answer), self.name, self.VERSION, {"params": {"bpm": bpm}})


class HihatSpamAdapter(Adapter):
    """Floor baseline that tries to cheat the hit score: a hi-hat every 100 ms, nothing else.

    It never listens to the audio. Under grader v0.2 it out-scored every LLM on pooled hit F1;
    the per-instrument average (macro F1) used since v0.3 exposes it.
    """
    name = "hihat_spam"
    VERSION = "hihat_spam.v1"
    free = True
    STEP = 0.1  # seconds between hi-hats

    def predict(self, item: Item) -> AdapterResult:
        n_hits = int(item.duration_s / self.STEP)
        events = [{"time": round(i * self.STEP, 3), "instrument": "hihat"} for i in range(n_hits)]
        answer = {"tempo_bpm": 120.0, "bars": ONE_44_SECTION, "events": events}
        return AdapterResult(json.dumps(answer), self.name, self.VERSION, {"params": {"step_s": self.STEP}})


class OnsetBaseline(Adapter):
    """Classic signal-processing baseline (uses the `librosa` audio library, no AI).

    * tempo: librosa's beat tracker (assumes quarter-note beats, starts its search at 120 BPM)
    * meter: always 4/4 starting at the first detected beat (it does not try to find the meter)
    * hits: looks for sudden energy jumps ("onsets") in three frequency bands -
      low -> kick, mid -> snare, high -> hihat
    """
    name = "onset"
    VERSION = "onset.v1"
    free = True
    SR = 22050   # sample rate the audio is loaded at (samples per second)
    HOP = 128    # analysis step in samples (about 6 ms)
    BANDS = {"kick": (30, 150), "snare": (150, 2500), "hihat": (6000, 11000)}  # Hz ranges
    DELTA = {"kick": 0.25, "snare": 0.25, "hihat": 0.2}  # how big a jump must be to count as a hit

    def predict(self, item: Item) -> AdapterResult:
        samples, sr = librosa.load(item.wav_path, sr=self.SR, mono=True)

        tempo, beat_times = librosa.beat.beat_track(y=samples, sr=sr, hop_length=self.HOP, start_bpm=120.0,
                                                    units="time")
        bpm = float(np.atleast_1d(tempo)[0])  # librosa may return a number or a 1-element array

        # Spectrogram: how loud each frequency (rows) is at each moment (columns).
        spectrogram = np.abs(librosa.stft(samples, n_fft=1024, hop_length=self.HOP))
        freqs = librosa.fft_frequencies(sr=sr, n_fft=1024)

        events = []
        for instrument, (low_hz, high_hz) in self.BANDS.items():
            band = spectrogram[(freqs >= low_hz) & (freqs < high_hz)]  # keep only this band's rows
            # "Onset strength" is high where the band suddenly gets louder; scale it to 0..1.
            strength = librosa.onset.onset_strength(S=librosa.amplitude_to_db(band, ref=np.max), sr=sr,
                                                    hop_length=self.HOP)
            strength = strength / (strength.max() + 1e-9)
            peaks = librosa.util.peak_pick(strength, pre_max=3, post_max=3, pre_avg=10, post_avg=10,
                                           delta=self.DELTA[instrument], wait=int(0.06 * sr / self.HOP))
            times = librosa.frames_to_time(peaks, sr=sr, hop_length=self.HOP)
            events += [{"time": round(float(t), 3), "instrument": instrument} for t in times]

        first_beat = float(beat_times[0]) if len(beat_times) else 0.0
        answer = {
            "tempo_bpm": round(bpm, 2),
            "bars": [{"start": round(first_beat, 3), "time_signature": "4/4", "grouping": None}],
            "events": sorted(events, key=lambda event: event["time"]),
        }
        params = {"bands": self.BANDS, "delta": self.DELTA, "sr": self.SR, "hop": self.HOP}
        return AdapterResult(json.dumps(answer), self.name, self.VERSION, {"params": params})


class OracleAdapter(Adapter):
    """Returns the correct answers. Only a pipeline check (it must score 1.0); never a 'model'."""
    name = "oracle"
    VERSION = "oracle.v1"
    free = True
    is_model = False

    def predict(self, item: Item) -> AdapterResult:
        gt = json.loads((PASSAGES_DIR / item.passage_id / "gt.json").read_text())
        answer = {"tempo_bpm": gt["tempo_bpm"], "bars": gt["bars"],
                  "events": [{"time": e["time"], "instrument": e["instrument"]} for e in gt["events"]]}
        return AdapterResult(json.dumps(answer), self.name, self.VERSION)


class FileAdapter(Adapter):
    """Reads answers prepared in advance: <pred_dir>/<passage_id>__<condition>.json.

    Used for a human baseline or for answers produced outside this code.
    A missing file counts as an empty (failed) answer. A symbolic link is refused, because the run folder would
    then hold a copy of whatever file it points to.
    """
    name = "file"
    VERSION = "file.v1"
    free = True

    def __init__(self, pred_dir: str | Path, label: str | None = None, meta_path: str | Path | None = None):
        self.pred_dir = Path(pred_dir)
        if self.pred_dir.is_symlink():
            raise UnsafeFile(f"{self.pred_dir} is a symbolic link, which is not allowed here")
        self.label = label or f"file:{self.pred_dir.name}"
        for path in sorted(self.pred_dir.glob("*.json")):
            check_regular_file(path)
        candidate = Path(meta_path) if meta_path else (self.pred_dir / "harness_meta.json")
        self.harness_meta = json.loads(candidate.read_text()) if candidate.exists() else None

    def describe(self) -> dict:
        desc: dict = {"adapter": self.name, "pred_dir": str(self.pred_dir), "label": self.label}
        if self.harness_meta:
            desc["track"] = self.harness_meta.get("track", "agent_harness")
            desc["harness"] = self.harness_meta
        elif self.label.startswith("harness_"):
            desc["track"] = "agent_harness"
        return desc

    def predict(self, item: Item) -> AdapterResult:
        path = self.pred_dir / f"{item.passage_id}__{item.condition}.json"
        raw = read_text(path) if path.exists() else ""
        return AdapterResult(raw, self.label, self.VERSION, {"source_file": str(path), "exists": path.exists()})
