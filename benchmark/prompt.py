"""The exact instruction text sent to every model together with the audio.

FROZEN: results record the prompt's fingerprint (sha256), so changing even one character makes new
results incomparable with old ones. Never edit PROMPT: add a new prompt constant below with its own id and
register it as a new version in benchmark/versions.py.

Python note: a backslash at the end of a line inside the string joins it with the next line, so
the long paragraphs below are single lines in the real prompt.
"""
from __future__ import annotations

PROMPT_ID = "progdrumbench.prompt.v0.1"

PROMPT = """You are being evaluated on music listening. The attached audio is a short original drum passage \
(either isolated drums, or drums with bass and synth accompaniment). Listen to the whole clip and transcribe it.

Report:
1. tempo_bpm: the tempo as QUARTER-NOTE beats per minute (even if the meter is in eighths or sixteenths). \
The tempo is constant for the whole clip.
2. bars: the bar structure. Each entry gives the start time (seconds from the start of the file) of a bar, its \
time signature (e.g. "4/4", "7/8", "15/16") and, for odd/compound meters, its pulse grouping as a list of \
numbers in units of the denominator that sum to the numerator (e.g. 7/8 felt as 3+2+2 -> [3,2,2]). An entry \
stays in force for all following bars until the next entry, so you may list every bar or only the bars where \
the meter or grouping changes. Use null for grouping if you are unsure.
3. events: every drum hit you can hear, as {"time": seconds, "instrument": one of "kick", "snare", "hihat", \
"cymbal", "tom"}. "hihat" = closed/open hi-hat; "cymbal" = crash, ride, china, splash. Hits that happen at the \
same moment are separate events.

Times are in seconds from the start of the audio file, with millisecond precision.

Respond with ONLY a single JSON object, no prose and no code fences, exactly in this shape:
{"tempo_bpm": 137, "bars": [{"start": 0.0, "time_signature": "7/8", "grouping": [3, 2, 2]}], \
"events": [{"time": 0.0, "instrument": "kick"}, {"time": 0.438, "instrument": "snare"}]}"""
