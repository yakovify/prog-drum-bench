"""Turn the MIDI files into audio (WAV) files.

FluidSynth is a program that plays a MIDI file through a "SoundFont" (a file of instrument
samples; we use FluidR3_GM) and writes the sound to a WAV file. After that we tidy the audio so
every file has the same form: one channel (mono), exactly as long as the ground truth says,
loudest sample at -1 dBFS, 44.1 kHz 16-bit. Reverb and chorus are switched off: the kit stays
dry and the result is the same on every run.

The SHA-256 fingerprint of every WAV is stored ("pinned") in the manifest. Results from
different machines are only comparable when the audio is identical, so a changed fingerprint
is an error unless it is accepted on purpose with --repin.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from .generate import CONDITIONS, sha256_file
from .paths import DATASET_DIR, MANIFEST_PATH, SOUNDFONT, fluidsynth_cmd

SR = 44100  # sample rate: audio samples per second
PEAK = 10 ** (-1 / 20)  # -1 dBFS written as an amplitude (1.0 is the loudest a WAV can hold)
FS_GAIN = "0.5"  # FluidSynth output volume; low enough that the full mix never distorts


def render_midi(mid: Path, wav: Path, duration_s: float) -> None:
    """Render one MIDI file to `wav`, exactly `duration_s` seconds long."""
    binary, env = fluidsynth_cmd()
    if not SOUNDFONT.exists():
        raise FileNotFoundError(f"SoundFont missing: {SOUNDFONT} (run scripts/install_deps.sh)")
    # FluidSynth writes into a temporary directory that is deleted when the `with` block ends.
    with tempfile.TemporaryDirectory() as temp_dir:
        raw = Path(temp_dir) / "raw.wav"
        # Flags: -ni = no MIDI input device, no interactive shell; -q = quiet;
        # -R 0 / -C 0 = reverb / chorus off; -g = gain; -r = sample rate;
        # -T wav -O s16 -F file = write a 16-bit WAV file instead of playing sound.
        cmd = [binary, "-ni", "-q", "-R", "0", "-C", "0", "-g", FS_GAIN, "-r", str(SR),
               "-o", "synth.polyphony=256", "-T", "wav", "-O", "s16", "-F", str(raw), str(SOUNDFONT), str(mid)]
        subprocess.run(cmd, check=True, env=env, capture_output=True)  # check=True: raise if it fails
        audio, sample_rate = sf.read(raw, dtype="float64", always_2d=True)
    assert sample_rate == SR

    mono = audio.mean(axis=1)  # average of the left and right channel
    # Cut off, or fill up with silence, to exactly the wanted number of samples.
    n_samples = int(round(duration_s * SR))
    if len(mono) >= n_samples:
        mono = mono[:n_samples]
    else:
        mono = np.pad(mono, (0, n_samples - len(mono)))
    # Scale so the loudest sample sits exactly at PEAK.
    peak = float(np.max(np.abs(mono)))
    if peak > 0:
        mono = mono * (PEAK / peak)
    sf.write(wav, mono, SR, subtype="PCM_16")


def _render_settings() -> dict:
    """What the audio was made with; stored in the manifest so a render can be reproduced."""
    binary, env = fluidsynth_cmd()
    version_lines = subprocess.run([binary, "--version"], env=env, capture_output=True, text=True).stdout.splitlines()
    return {"synth": "fluidsynth", "soundfont": SOUNDFONT.name, "soundfont_sha256": sha256_file(SOUNDFONT),
            "sample_rate": SR, "channels": 1, "subtype": "PCM_16", "reverb": False, "chorus": False,
            "gain": float(FS_GAIN), "peak_dbfs": -1.0,
            "synth_version": version_lines[0].strip() if version_lines else "unknown"}


def render_all(only: list[str] | None = None, repin: bool = False) -> dict:
    """Render the WAVs (all passages, or just the ids in `only`) and pin their hashes in the manifest.

    A WAV whose hash differs from the one already pinned means the audio is not reproducible
    (different synth version, SoundFont or platform). That raises an error and leaves the
    manifest untouched, unless `repin=True` says the new audio is accepted.
    """
    manifest = json.loads(MANIFEST_PATH.read_text())
    manifest["render"] = _render_settings()
    changed_wavs = []
    for entry in manifest["passages"]:
        if only and entry["passage_id"] not in only:
            continue
        gt = json.loads((DATASET_DIR / entry["gt"]).read_text())
        for condition in CONDITIONS:
            files = entry["conditions"][condition]
            wav = DATASET_DIR / files["wav"]
            render_midi(DATASET_DIR / files["midi"], wav, gt["duration_s"])
            new_hash = sha256_file(wav)
            if files.get("wav_sha256") not in (None, new_hash):  # a pin exists and it is different
                changed_wavs.append(files["wav"])
            files["wav_sha256"] = new_hash
            print(f"rendered {files['wav']}")
    if changed_wavs and not repin:  # manifest left untouched, so `verify` keeps flagging the mismatch
        raise RuntimeError(f"{len(changed_wavs)} WAV(s) differ from the pinned sha256 (e.g. {changed_wavs[0]}); "
                           "results recorded against the old audio are not comparable. "
                           "Re-run with --repin to accept the new audio.")
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest
