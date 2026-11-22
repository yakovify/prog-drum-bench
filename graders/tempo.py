"""Tempo scoring: is the predicted BPM right?

Two scores, both 0.0 or 1.0:
* acc1 - the prediction is within 2% of the true tempo.
* acc2 - like acc1, but also accepts common "metrical" mistakes such as half or double tempo
  (the model felt the pulse correctly but counted it at a different note value).
"""
from __future__ import annotations

from .config import TEMPO_METRICAL_FACTORS, TEMPO_REL_TOL


def score_tempo(gt_bpm: float, pred_bpm: float | None) -> dict:
    """Compare a predicted tempo with the ground-truth ("gt") tempo."""
    if pred_bpm is None or pred_bpm <= 0:
        return {"pred_bpm": None, "abs_err": None, "rel_err": None, "acc1": 0.0, "acc2": 0.0, "metrical_factor": None}
    abs_err = abs(pred_bpm - gt_bpm)
    rel_err = abs_err / gt_bpm
    # The tiny 1e-12 keeps a prediction that is exactly on the limit from failing due to float rounding.
    acc1 = rel_err <= TEMPO_REL_TOL + 1e-12

    # `factor` = which multiple of the true tempo the prediction matches (1.0 = the tempo itself).
    factor = 1.0 if acc1 else None
    if not acc1:
        for candidate in TEMPO_METRICAL_FACTORS:
            if abs(pred_bpm - gt_bpm * candidate) <= TEMPO_REL_TOL * gt_bpm * candidate + 1e-12:
                factor = candidate
                break
    return {"pred_bpm": pred_bpm, "abs_err": abs_err, "rel_err": rel_err, "acc1": float(acc1),
            "acc2": float(factor is not None), "metrical_factor": factor}
