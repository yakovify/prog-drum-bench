"""Write the dataset files for every passage: MIDI files, the ground truth, and the manifest.

For each passage this creates, inside dataset/passages/<passage id>/:
* isolated_drums.mid - only the drums
* full_mix.mid       - the drums plus bass, guitar and pad
* gt.json            - the ground truth (the correct answers a model is graded against)

and one dataset/manifest.json listing every file with its SHA-256 hash (a fingerprint of the
file's content), so any accidental change to the dataset is noticed.

Running this twice gives byte-identical files. The audio (WAV) is made later by render.py.

MIDI background: a MIDI file is a list of tracks, and a track is a list of messages such as
"note on" and "note off". Every message stores the time *since the previous message* in ticks.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import mido

from .passages import GM_TO_CLASS, PPQ, Passage, accompaniment, build_passages
from .paths import MANIFEST_PATH, PASSAGES_DIR

GT_SCHEMA_VERSION = "progdrumbench.gt.v0"
CONDITIONS = ("isolated_drums", "full_mix")  # the two versions of every passage
DRUM_CH = 9  # MIDI channel 10 (counted from 0) is always the drum kit
PARTS = {  # part: (channel, General MIDI instrument number, volume)
    "bass": (0, 33, 100),    # Electric Bass (finger)
    "guitar": (1, 30, 72),   # Distortion Guitar (power fifths)
    "pad": (2, 89, 60),      # Pad 2 (warm)
}
DRUM_VOLUME = 110
VOLUME_CONTROL = 7  # MIDI "control change" number 7 sets a channel's volume

# Several messages can share one tick. This number decides which comes first (lower = earlier):
# set-up messages, then note-offs, then note-ons, so a note is never cut by its own repeat.
ORDER_SETUP, ORDER_NOTE_OFF, ORDER_NOTE_ON = 0, 1, 2


def sha256_file(path: Path) -> str:
    """The SHA-256 fingerprint of a file's content, as text."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _track(events: list[tuple[int, int, mido.Message]], name: str) -> mido.MidiTrack:
    """Build a MIDI track from (tick, order, message) tuples, where tick counts from the start.

    The tuples are sorted, then every tick is converted to "ticks since the previous message".
    """
    track = mido.MidiTrack()
    track.append(mido.MetaMessage("track_name", name=name, time=0))
    previous_tick = 0
    for tick, _order, message in sorted(events, key=lambda event: (event[0], event[1])):
        track.append(message.copy(time=tick - previous_tick))
        previous_tick = tick
    track.append(mido.MetaMessage("end_of_track", time=0))
    return track


def _conductor(passage: Passage) -> mido.MidiTrack:
    """The track without notes: the tempo, and a time-signature message wherever it changes."""
    events = [(0, ORDER_SETUP, mido.MetaMessage("set_tempo", tempo=passage.tempo_us))]
    previous_ts = None
    for bar, bar_start in zip(passage.bars, passage.bar_ticks):
        if bar.ts != previous_ts:
            events.append((bar_start, ORDER_NOTE_OFF, mido.MetaMessage(
                "time_signature", numerator=bar.num, denominator=bar.den,
                clocks_per_click=24, notated_32nd_notes_per_beat=8)))
            previous_ts = bar.ts
    return _track(events, "conductor")


def _drum_track(passage: Passage) -> mido.MidiTrack:
    """The drum track: every hit is a note-on, with a note-off a 64th note later."""
    events = [(0, ORDER_SETUP, mido.Message("control_change", channel=DRUM_CH, control=VOLUME_CONTROL,
                                            value=DRUM_VOLUME))]
    for hit in passage.hits:
        events.append((hit.tick, ORDER_NOTE_ON,
                       mido.Message("note_on", channel=DRUM_CH, note=hit.note, velocity=hit.velocity)))
        events.append((hit.tick + PPQ // 16, ORDER_NOTE_OFF,
                       mido.Message("note_off", channel=DRUM_CH, note=hit.note, velocity=0)))
    return _track(events, "drums")


def _part_track(name: str, notes: list[tuple[int, int, int, int]]) -> mido.MidiTrack:
    """The track of one band part. `notes` is a list of (start_tick, length_ticks, note, velocity)."""
    channel, program, volume = PARTS[name]
    events = [(0, ORDER_SETUP, mido.Message("program_change", channel=channel, program=program)),
              (0, ORDER_SETUP, mido.Message("control_change", channel=channel, control=VOLUME_CONTROL,
                                            value=volume))]
    for start, length, note, velocity in notes:
        events.append((start, ORDER_NOTE_ON,
                       mido.Message("note_on", channel=channel, note=note, velocity=velocity)))
        events.append((start + length, ORDER_NOTE_OFF,
                       mido.Message("note_off", channel=channel, note=note, velocity=0)))
    return _track(events, name)


def build_midi(passage: Passage, condition: str) -> mido.MidiFile:
    """The MIDI file of one passage. `condition` is "isolated_drums" or "full_mix"."""
    midi = mido.MidiFile(type=1, ticks_per_beat=PPQ)  # type 1 = several tracks played together
    midi.tracks.append(_conductor(passage))
    midi.tracks.append(_drum_track(passage))
    if condition == "full_mix":
        for name, notes in accompaniment(passage).items():
            midi.tracks.append(_part_track(name, notes))
    return midi


def ground_truth(passage: Passage) -> dict:
    """The correct answers for one passage, with all times in seconds (see schema/gt.schema.json)."""
    bars = []
    for bar, bar_start in zip(passage.bars, passage.bar_ticks):
        bars.append({"start": round(passage.tick_to_s(bar_start), 6), "time_signature": bar.ts,
                     "grouping": list(bar.grouping) if bar.grouping else None})
    events = []
    for hit in passage.hits:
        events.append({"time": round(passage.tick_to_s(hit.tick), 6), "instrument": GM_TO_CLASS[hit.note],
                       "gm_note": hit.note, "velocity": hit.velocity})
    return {
        "schema_version": GT_SCHEMA_VERSION,
        "passage_id": passage.id,
        "title": passage.title,
        "difficulty": passage.difficulty,
        "description": passage.description,
        "duration_s": passage.duration_s,
        "music_end_s": round(passage.music_end_s, 6),
        "tempo_bpm": passage.bpm,
        "tempo_note": "quarter",
        "bars": bars,
        "events": events,
    }


def _write_passage(passage: Passage, out_dir: Path) -> dict:
    """Write one passage's gt.json and MIDI files; return its entry for the manifest."""
    passage_dir = out_dir / passage.id
    passage_dir.mkdir(exist_ok=True)
    gt = ground_truth(passage)
    (passage_dir / "gt.json").write_text(json.dumps(gt, indent=1) + "\n")
    entry = {"passage_id": passage.id, "difficulty": passage.difficulty, "tempo_bpm": passage.bpm,
             # dict.fromkeys removes duplicates but keeps the order of first appearance.
             "meters": list(dict.fromkeys(bar["time_signature"] for bar in gt["bars"])),
             "n_bars": len(gt["bars"]), "n_events": len(gt["events"]),
             "duration_s": gt["duration_s"], "gt": f"passages/{passage.id}/gt.json",
             "gt_sha256": sha256_file(passage_dir / "gt.json"), "conditions": {}}
    for condition in CONDITIONS:
        midi_path = passage_dir / f"{condition}.mid"
        build_midi(passage, condition).save(midi_path)
        entry["conditions"][condition] = {"midi": f"passages/{passage.id}/{condition}.mid",
                                          "midi_sha256": sha256_file(midi_path),
                                          "wav": f"passages/{passage.id}/{condition}.wav"}
    return entry


def _keep_wav_hashes(manifest: dict, old_manifest: dict) -> None:
    """Copy the audio hashes recorded by render.py from the old manifest into the new one.

    A hash is only kept when the MIDI file is unchanged; changed MIDI needs a new render.
    """
    old_entries = {entry["passage_id"]: entry for entry in old_manifest["passages"]}
    for entry in manifest["passages"]:
        old_conditions = old_entries.get(entry["passage_id"], {}).get("conditions", {})
        for condition, files in entry["conditions"].items():
            old_files = old_conditions.get(condition, {})
            if old_files.get("midi_sha256") == files["midi_sha256"] and "wav_sha256" in old_files:
                files["wav_sha256"] = old_files["wav_sha256"]


def generate(out_dir: Path = PASSAGES_DIR) -> dict:
    """Write all passages into `out_dir` and return the manifest.

    The manifest file itself is only read and written for the real dataset directory, so that
    generating into a temporary directory (as the tests do) never touches it.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"schema_version": "progdrumbench.manifest.v0",
                "passages": [_write_passage(passage, out_dir) for passage in build_passages()]}
    if out_dir == PASSAGES_DIR:
        if MANIFEST_PATH.exists():
            _keep_wav_hashes(manifest, json.loads(MANIFEST_PATH.read_text()))
        MANIFEST_PATH.write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest
