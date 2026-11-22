"""Frozen v0 scoring constants (see SPEC.md §6). Changing any value = new benchmark version."""
GRADER_VERSION = "progdrumbench.grader.v0.3"

TEMPO_REL_TOL = 0.02                                    # Acc1: |pred-gt| <= 2% of gt
TEMPO_METRICAL_FACTORS = (1 / 3, 1 / 2, 2 / 3, 3 / 2, 2, 3)  # Acc2: octave / dotted / triple errors
METER_GRID_S = 0.01                                     # time-weighted meter accuracy sampling step
METER_CHANGE_TOL_S = 0.10                               # meter-change boundary tolerance
DOWNBEAT_TOL_S = 0.07                                   # bar-line (downbeat) tolerance
ONSET_TOL_S = 0.05                                      # drum-hit onset tolerance (±50 ms)
MERGE_WINDOW_S = 0.03                                   # same-class events closer than this merge
MAX_EXPANDED_BARS = 2000                                # safety cap when expanding predicted bars

SCORED_CLASSES = ("kick", "snare", "cymbal")            # primary: hi-hat and cymbals merged
STRICT_CLASSES = ("kick", "snare", "hihat", "cymbal")   # diagnostic: hi-hat vs cymbal separated
PRIMARY_CLASS_MAP = {"kick": "kick", "snare": "snare", "hihat": "cymbal", "cymbal": "cymbal"}  # tom -> ignored
