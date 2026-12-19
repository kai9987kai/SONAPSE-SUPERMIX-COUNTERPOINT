"""Paired v4 gains over the four new families and the consistency gate."""
from fractions import Fraction
from math import ceil, lcm

import numpy as np

from frontier.stats import _intervals
from .cohort import CELLS, PRIMARY


def contrast(target, baseline, cells, draws, seed):
    """Compare paired Boolean outcomes for one metric, budget and seed panel."""
    target, baseline, cells = map(np.asarray, (target, baseline, cells))
    if target.ndim != 2 or target.shape != baseline.shape or len(target) < 2:
        raise ValueError("expected equal seed-by-pair matrices with at least two seeds")
    if target.dtype != np.bool_ or baseline.dtype != np.bool_:
        raise ValueError("pair scores must be Boolean")
    if cells.shape != (target.shape[1],) or any(
            not isinstance(c, str) or c not in CELLS for c in cells):
        raise ValueError("expected one registered family per pair")
    for name, value, minimum in (("draws", draws, 1), ("seed", seed, 0)):
        if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or value < minimum:
            raise ValueError(f"{name} must be an integer >= {minimum}")

    ids = {c: np.flatnonzero(cells == c) for c in CELLS}
    if any(not len(ids[c]) for c in PRIMARY):
        raise ValueError("all four primary families are required")
    delta = target.astype(np.int8) - baseline
    panels = [delta[:, ids[c]].T for c in PRIMARY]
    # Equal family weights with exact cancellation of opposing seed gains.
    common = lcm(*(len(panel) for panel in panels))
    scales = [common // len(panel) for panel in panels]
    denominator = common * len(PRIMARY)
    total = denominator * len(target)
    if total > 2**53:
        raise ValueError("family sizes exceed the exact integer range of float64")
    units = sum(panel.sum(axis=0) * scale for panel, scale in zip(panels, scales))
    # The frozen v3 helper accepts any number of strata. Each stratum gets
    # its own layout stream, with shared seed weights across all four.
    layout, crossed, seed_only = _intervals(panels, scales, units, denominator,
                                            int(draws), int(seed))

    def rate(scores):
        return sum(int(scores[:, ids[c]].sum()) * weight
                   for c, weight in zip(PRIMARY, scales)) / total

    return {
        "targeted": rate(target), "baseline": rate(baseline), "gain": int(units.sum()) / total,
        "ci95": layout, "crossed95": crossed, "seed95": seed_only,
        "by_cell": {c: float(delta[:, v].mean()) for c, v in ids.items() if len(v)},
        "per_seed": (units / denominator).tolist(),
        "wins": int((units > 0).sum()), "ties": int((units == 0).sum()),
        "losses": int((units < 0).sum()),
        "only_targeted": sum(int((panel == 1).sum()) for panel in panels),
        "only_baseline": sum(int((panel == -1).sum()) for panel in panels),
        "leave_one_out": ((units.sum() - units) / (total - denominator)).tolist(),
    }


def gate(result, win_rate=0.8):
    """Check consistency for one nominated comparison at one budget."""
    if (isinstance(win_rate, bool) or not isinstance(win_rate, (float, int, np.integer, np.floating))
            or not 0 < win_rate <= 1):
        raise ValueError("win rate must be a fraction in (0, 1]")
    gains = np.asarray(result["per_seed"], dtype=float)
    if gains.ndim != 1 or len(gains) < 2 or not (np.abs(gains) <= 1).all():
        raise ValueError("invalid paired seed gains")
    counts = [int((gains > 0).sum()), int((gains == 0).sum()), int((gains < 0).sum())]
    if counts != [result[k] for k in ("wins", "ties", "losses")]:
        raise ValueError("reported seed counts disagree with paired gains")
    lower, upper = result["crossed95"]
    shifts = [result["by_cell"][c] for c in PRIMARY]
    if not -1 <= lower <= upper <= 1 or not all(-1 <= x <= 1 for x in shifts):
        raise ValueError("invalid interval or primary gap")
    required = ceil(Fraction(str(win_rate)) * len(gains))
    wins, families, crossed = counts[0] >= required, min(shifts) > 0, lower > 0
    return {"pass": bool(wins and families and crossed), "required_wins": required,
            "wins": wins, "families": bool(families), "crossed": bool(crossed)}
