"""The 10 drum passages of ProgDrumBench v0, written as plain rules (no randomness).

Everything else is derived from the `Passage` objects built here: the MIDI files, the audio and
the ground truth (the correct answers). Because they share one source, the correct answers can
never drift away from what is actually played.

Vocabulary used in this file:
* tick           - the MIDI unit of time. There are `PPQ` ticks in one quarter note.
* time signature - "7/8" means 7 pulses per bar, each pulse an eighth note.
                   `num` is the top number (7), `den` the bottom number (8).
* pulse          - one note of length 1/den (an eighth note in 7/8).
* grouping       - how the pulses of a bar are felt, e.g. 7/8 as 3+2+2.
* velocity       - how hard a note is hit, 1..127.

Python notes:
* `@dataclass` writes the `__init__` for a class from the listed fields.
  `frozen=True` makes the objects read-only after creation.
* `@property` lets a method be read like a field: `bar.ticks`, not `bar.ticks()`.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

PPQ = 960  # MIDI ticks per quarter note
TAIL_S = 1.5  # silence/decay appended after the last bar

# General MIDI note numbers of the drum sounds we play (MIDI channel 10 is the drum kit).
GM = {
    "kick": 36,          # Bass Drum 1
    "snare": 38,         # Acoustic Snare
    "hihat_closed": 42,
    "hihat_open": 46,
    "crash": 49,         # Crash Cymbal 1
    "ride": 51,          # Ride Cymbal 1
    "tom_hi": 50, "tom_himid": 48, "tom_lowmid": 45, "tom_low": 43, "tom_floor": 41,
}
# MIDI note number -> the instrument name used in the ground truth and in model answers.
GM_TO_CLASS = {
    35: "kick", 36: "kick",
    37: "snare", 38: "snare", 40: "snare",
    42: "hihat", 44: "hihat", 46: "hihat",
    49: "cymbal", 51: "cymbal", 52: "cymbal", 53: "cymbal", 55: "cymbal", 57: "cymbal", 59: "cymbal",
    41: "tom", 43: "tom", 45: "tom", 47: "tom", 48: "tom", 50: "tom",
}
# The toms of a fill, played from the highest to the lowest.
FILL_TOMS = ["tom_hi", "tom_himid", "tom_lowmid", "tom_low", "tom_floor"]


@dataclass(frozen=True)
class BarSpec:
    """The recipe for one bar: its time signature plus a few switches for what is played."""
    num: int                 # top number of the time signature
    den: int                 # bottom number of the time signature (4, 8 or 16)
    grouping: tuple[int, ...] | None = None  # e.g. (3, 2, 2), counted in pulses; None = not scored
    cymbal: str = "hihat"    # "hihat" or "ride": which cymbal keeps time
    crash: bool = False      # crash cymbal on the first beat
    fill: bool = False       # tom fill in the second half of the bar
    double_kick: bool = False  # extra kick right after each kick (metal feel)

    @property
    def ts(self) -> str:
        """The time signature as text, e.g. "7/8"."""
        return f"{self.num}/{self.den}"

    @property
    def pulse_ticks(self) -> int:
        """Length of one pulse in ticks (an eighth note is half a quarter note, and so on)."""
        return PPQ * 4 // self.den

    @property
    def ticks(self) -> int:
        """Length of the whole bar in ticks."""
        return self.num * self.pulse_ticks


@dataclass
class DrumHit:
    """One drum stroke."""
    tick: int      # when, counted from the start of the passage
    note: int      # which drum (General MIDI note number, see `GM`)
    velocity: int  # how hard


@dataclass
class Passage:
    """One benchmark passage: a list of bars at a fixed tempo, plus the drum hits they produce."""
    id: str
    title: str
    difficulty: str  # "normal", "prog" or "nightmare"
    bpm: int         # tempo in quarter notes per minute
    bars: list[BarSpec]
    description: str
    # The two lists below are filled in by `_finalize`. `field(default_factory=list)` gives every
    # passage its own new empty list (a plain `= []` would be shared by all passages).
    hits: list[DrumHit] = field(default_factory=list)
    bar_ticks: list[int] = field(default_factory=list)  # start tick of each bar

    @property
    def tempo_us(self) -> int:
        """The tempo the way MIDI stores it: microseconds per quarter note."""
        microseconds = 60_000_000 // self.bpm
        assert microseconds * self.bpm == 60_000_000, "bpm must divide 60e6 so MIDI tempo is exact"
        return microseconds

    def tick_to_s(self, tick: int) -> float:
        """Convert a tick position to seconds."""
        return tick * self.tempo_us / 1e6 / PPQ

    @property
    def end_tick(self) -> int:
        """The tick where the last bar ends."""
        return self.bar_ticks[-1] + self.bars[-1].ticks

    @property
    def music_end_s(self) -> float:
        """The time in seconds where the last bar ends."""
        return self.tick_to_s(self.end_tick)

    @property
    def duration_s(self) -> float:
        """Length of the audio file in seconds: the music plus the silent tail."""
        return round(self.music_end_s + TAIL_S, 6)


# --- Turning a bar recipe into drum hits ------------------------------------------------------

def _groups(bar: BarSpec) -> list[int]:
    """The bar's grouping as a list; a bar without a grouping counts as one big group."""
    if bar.grouping:
        assert sum(bar.grouping) == bar.num, (bar, "grouping must sum to numerator")
        return list(bar.grouping)
    return [bar.num]


def _bar_hits(bar: BarSpec, start: int) -> list[DrumHit]:
    """All drum hits of one bar. `start` is the tick where the bar begins.

    Inside this function `t` is always a tick position counted from the start of the bar.
    """
    hits: list[DrumHit] = []
    pulse = bar.pulse_ticks

    def add(t: int, drum: str, velocity: int) -> None:
        hits.append(DrumHit(start + t, GM[drum], velocity))

    timekeeper = "ride" if bar.cymbal == "ride" else "hihat_closed"
    # The groove stops where the fill starts: at the middle of the bar, rounded down to a pulse.
    # Without a fill, `fill_from` lies past the end of the bar, so nothing is cut off.
    fill_from = (bar.ticks // 2) // pulse * pulse if bar.fill else bar.ticks + 1

    if bar.den == 4:
        # Straight rock beat: cymbal on every eighth note, kick and snare taking turns on the beats.
        for eighth in range(bar.num * 2):
            t = eighth * pulse // 2
            if t >= fill_from:
                break
            if not (bar.crash and t == 0):  # the crash replaces the first cymbal note
                add(t, timekeeper, 100 if eighth % 2 == 0 else 72)
        for beat in range(bar.num):
            t = beat * pulse
            if t >= fill_from:
                break
            if beat % 2 == 0:
                add(t, "kick", 110)
            else:
                add(t, "snare", 112)
        if bar.num == 4 and 5 * pulse // 2 < fill_from:
            add(5 * pulse // 2, "kick", 96)  # extra kick on the "and" of beat 3
    else:
        # Odd meters (x/8, x/16): kick and snare take turns on the first pulse of each group.
        position = 0  # pulses already used by earlier groups
        for group_index, group_size in enumerate(_groups(bar)):
            group_start = position * pulse
            is_kick_group = group_index % 2 == 0
            if group_start < fill_from:
                if is_kick_group:
                    add(group_start, "kick", 110)
                else:
                    add(group_start, "snare", 112)
                if bar.double_kick and is_kick_group:
                    step = pulse // 2 if bar.den == 8 else pulse  # one sixteenth note later
                    if group_start + step < fill_from:
                        add(group_start + step, "kick", 96)
            # Cymbal on every eighth note: every pulse in x/8, every second pulse in x/16.
            stride = 1 if bar.den == 8 else 2
            for k in range(0, group_size, stride):
                t = (position + k) * pulse
                if t >= fill_from:
                    break
                if bar.crash and t == 0:
                    continue
                add(t, timekeeper, 100 if k == 0 else 72)  # accent the start of the group
            position += group_size

    if bar.crash:
        add(0, "crash", 115)
    if bar.fill:
        # Sixteenth notes running down the toms until the end of the bar.
        step = pulse // 2 if bar.den in (4, 8) else pulse
        n_notes = (bar.ticks - fill_from) // step
        for i in range(n_notes):
            tom = FILL_TOMS[min(i * len(FILL_TOMS) // max(n_notes, 1), len(FILL_TOMS) - 1)]
            add(fill_from + i * step, tom, 105)
    return hits


def _finalize(passage: Passage) -> Passage:
    """Fill in `bar_ticks` and `hits` by walking through the bars one after another."""
    tick = 0
    passage.bar_ticks, passage.hits = [], []
    for bar in passage.bars:
        passage.bar_ticks.append(tick)
        passage.hits.extend(_bar_hits(bar, tick))
        tick += bar.ticks
    passage.hits.sort(key=lambda hit: (hit.tick, hit.note))
    return passage


def _repeat(n: int, crash_on: tuple[int, ...] = (), **bar_settings) -> list[BarSpec]:
    """`n` equal bars, with a crash cymbal on the bars whose index is listed in `crash_on`.

    `**bar_settings` collects all other named arguments and hands them on to `BarSpec`.
    """
    return [BarSpec(crash=(i in crash_on), **bar_settings) for i in range(n)]


def build_passages() -> list[Passage]:
    """Build the 10 passages. Each call returns new objects with identical content."""
    passages: list[Passage] = []

    bars = _repeat(8, crash_on=(0, 4), num=4, den=4)
    passages.append(Passage("p01_44_basic", "4/4 basic rock groove", "normal", 120, bars,
                            "Straight 8th-note hi-hat, kick on 1/3 (+and of 3), snare on 2/4."))

    bars = _repeat(12, crash_on=(0, 8), num=6, den=8, grouping=(3, 3))
    passages.append(Passage("p02_68", "6/8 compound groove", "normal", 150, bars,
                            "Kick on 1, snare on 4, hi-hat on every 8th (dotted-quarter pulse = 100)."))

    bars = _repeat(16, crash_on=(0, 8), num=5, den=8, grouping=(3, 2))
    passages.append(Passage("p03_58", "5/8 grouped 3+2", "prog", 160, bars, "Kick/snare on group starts 3+2."))

    bars = _repeat(10, crash_on=(0, 5), num=7, den=8, grouping=(3, 2, 2))
    passages.append(Passage("p04_78_322", "7/8 grouped 3+2+2", "prog", 125, bars,
                            "Same tempo/kit as p05; only the grouping differs."))

    bars = _repeat(10, crash_on=(0, 5), num=7, den=8, grouping=(2, 2, 3))
    passages.append(Passage("p05_78_223", "7/8 grouped 2+2+3", "prog", 125, bars,
                            "Same tempo/kit as p04; only the grouping differs."))

    bars = []
    for i in range(5):
        bars.append(BarSpec(7, 8, (3, 2, 2), crash=(i == 0)))
        bars.append(BarSpec(4, 4))
    passages.append(Passage("p06_alt_78_44", "Alternating 7/8 (3+2+2) and 4/4", "prog", 120, bars,
                            "Meter changes every bar."))

    bars = (_repeat(5, crash_on=(0,), num=9, den=8, grouping=(2, 2, 2, 3))
            + _repeat(5, crash_on=(0,), num=9, den=8, grouping=(2, 2, 2, 3), cymbal="ride"))
    passages.append(Passage("p07_98", "9/8 grouped 2+2+2+3", "prog", 150, bars,
                            "Hi-hat for 5 bars, then ride for 5 bars."))

    # `replace(bar, ...)` makes a copy of a (read-only) bar with some fields changed.
    bars = _repeat(9, crash_on=(0, 4, 8), num=11, den=8, grouping=(3, 3, 3, 2), double_kick=True)
    bars[7] = replace(bars[7], fill=True)
    bars[8] = replace(bars[8], cymbal="ride")
    passages.append(Passage("p08_118", "11/8 grouped 3+3+3+2", "nightmare", 160, bars,
                            "Double-kick accents, tom fill in bar 8, ride in the last bar."))

    bars = _repeat(8, crash_on=(0, 4, 7), num=15, den=16, grouping=(4, 4, 4, 3))
    bars[6] = replace(bars[6], fill=True)
    passages.append(Passage("p09_1516", "15/16 grouped 4+4+4+3", "nightmare", 100, bars,
                            "Sixteenth-note meter with 8th-note hats inside each group; tom fill in bar 7."))

    bars = [
        BarSpec(4, 4, crash=True), BarSpec(4, 4),
        BarSpec(7, 8, (2, 2, 3), crash=True), BarSpec(7, 8, (2, 2, 3)),
        BarSpec(5, 8, (3, 2), crash=True, double_kick=True), BarSpec(5, 8, (3, 2), double_kick=True),
        BarSpec(15, 16, (4, 4, 4, 3), crash=True, cymbal="ride"), BarSpec(15, 16, (4, 4, 4, 3), cymbal="ride"),
        BarSpec(9, 8, (2, 2, 2, 3), crash=True), BarSpec(7, 8, (3, 2, 2), crash=True),
        BarSpec(7, 8, (3, 2, 2), fill=True), BarSpec(4, 4, crash=True),
    ]
    passages.append(Passage("p10_prog_changes", "Irregular meter-changing prog passage", "nightmare", 150, bars,
                            "4/4 -> 7/8 (2+2+3) -> 5/8 -> 15/16 -> 9/8 -> 7/8 (3+2+2) w/ fill -> 4/4."))

    return [_finalize(passage) for passage in passages]


# --- The band for the "full_mix" condition (original, rule-based) -----------------------------
ROOTS = [40, 43, 45, 38]  # bass notes E2 G2 A2 D2; the next one is taken every 2 bars


def accompaniment(passage: Passage) -> dict[str, list[tuple[int, int, int, int]]]:
    """The notes of the band that plays along with the drums in the full mix.

    Returns {part: [(start_tick, length_ticks, note, velocity), ...]} for the parts "bass",
    "guitar" and "pad". Bass and guitar play one note per group (per beat in x/4 bars); the pad
    holds a three-note chord for the whole bar.
    """
    bass, guitar, pad = [], [], []
    # enumerate gives the bar number; zip walks through two lists side by side.
    for i, (bar, bar_start) in enumerate(zip(passage.bars, passage.bar_ticks)):
        root = ROOTS[(i // 2) % len(ROOTS)]
        position = 0  # pulses already used by earlier groups
        for group_size in (_groups(bar) if bar.den != 4 else [1] * bar.num):
            t = bar_start + position * bar.pulse_ticks
            length = group_size * bar.pulse_ticks
            bass.append((t, int(length * 0.9), root, 100))
            guitar.append((t, int(length * 0.85), root + 12, 78))  # one octave above the bass
            guitar.append((t, int(length * 0.85), root + 19, 74))  # and a fifth above that
            position += group_size
        pad.append((bar_start, bar.ticks, root + 24, 50))
        pad.append((bar_start, bar.ticks, root + 28 if i % 4 < 2 else root + 27, 46))  # major, then minor third
        pad.append((bar_start, bar.ticks, root + 31, 46))
    return {"bass": bass, "guitar": guitar, "pad": pad}
