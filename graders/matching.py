"""Shared helpers: pair up predicted and true event times, and turn the counts into scores.

"ref" (reference) = the true times; "est" (estimate) = the predicted times.
"""
from __future__ import annotations

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching


def match_events(ref: list[float], est: list[float], tol: float) -> list[tuple[int, int]]:
    """Pair true and predicted times that are at most `tol` seconds apart.

    Returns (ref_index, est_index) pairs. Each time is used at most once, and the number of pairs
    is the largest possible ("maximum bipartite matching"), so the result does not depend on luck
    or ordering. Same pair count as the standard library mir_eval.util.match_events.
    """
    if not ref or not est:
        return []
    ref_times = np.asarray(ref, dtype=float)
    est_times = np.asarray(est, dtype=float)
    # Table of True/False: row = a true time, column = a predicted time, True = close enough.
    # The tiny 1e-9 makes pairs at exactly `tol` count despite float rounding (mir_eval does the same).
    close_enough = np.abs(ref_times[:, None] - est_times[None, :]) <= tol + 1e-9
    if not close_enough.any():
        return []
    # For each row, scipy gives the matched column, or -1 for "no partner".
    partner = maximum_bipartite_matching(csr_matrix(close_enough.astype(np.int8)), perm_type="column")
    return [(ref_i, int(est_i)) for ref_i, est_i in enumerate(partner) if est_i >= 0]


def prf(n_ref: int, n_est: int, tp: int) -> dict:
    """Precision, recall and F1 from three counts.

    n_ref = how many true events exist, n_est = how many were predicted,
    tp ("true positives") = how many predictions were matched to a true event.

    * precision = share of the predictions that were right
    * recall    = share of the true events that were found
    * f1        = one number combining both (their harmonic mean)

    Convention: nothing to find and nothing predicted is a perfect score.
    """
    if n_ref == 0 and n_est == 0:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0, "tp": 0, "fp": 0, "fn": 0}
    precision = tp / n_est if n_est else 0.0
    recall = tp / n_ref if n_ref else 0.0
    if n_ref == 0:
        recall = 1.0
    if n_est == 0:
        precision = 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 and tp > 0 else 0.0
    # fp ("false positives") = wrong predictions; fn ("false negatives") = true events that were missed.
    return {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": n_est - tp, "fn": n_ref - tp}


def merge_close(times: list[float], window: float) -> list[float]:
    """Merge events closer than `window` seconds: a chain of close events keeps only its earliest one."""
    merged: list[float] = []
    previous = None
    for time in sorted(times):
        if previous is None or time - previous >= window:
            merged.append(time)
        previous = time
    return merged
