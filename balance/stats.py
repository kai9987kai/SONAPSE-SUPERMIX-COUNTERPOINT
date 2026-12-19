"""Paired V10 comparisons and two distinct consistency criteria."""
from math import lcm
from functools import lru_cache

import numpy as np

from frontier.stats import _counts, _CHUNK
from pinpoint.stats import _lower95
from .cohort import CELLS, PRIMARY


def _pool(columns):
    """Group exactly equal layout vectors in first-seen order, as in V3.

    Sorting contiguous bytes avoids a structured dtype with many fields.
    """
    rows = np.ascontiguousarray(columns)
    keys = rows.view(np.dtype((np.void, rows.strides[0]))).ravel()
    _, first, counts = np.unique(keys,return_index=True,return_counts=True)
    if len(first)*16 <= len(rows):
        order = np.argsort(first)
        return rows[first[order]].astype(np.float64),counts[order]/len(rows)
    return np.ascontiguousarray(rows,dtype=np.float64),None


@lru_cache(2)
def _weights(seed,seeds,draws):
    stream = np.random.SeedSequence(seed).spawn(1)[0]
    rng = np.random.default_rng(stream)
    return rng.multinomial(seeds,np.full(seeds,1/seeds),size=draws).astype(np.float64)


def _intervals(panels, scales, units, denominator, draws, seed, inverse):
    """Columns index distinct table pairs. Expand them back into original seed order."""
    _, *streams = np.random.SeedSequence(seed).spawn(1 + len(panels))
    if not any(panel.any() for panel in panels):
        return [[0.,0.] for _ in range(3)]
    strata = [(np.random.default_rng(stream), len(panel), scale, *_pool(panel))
              for stream, panel, scale in zip(streams, panels, scales)]
    seeds = len(units)
    all_weights = _weights(seed,seeds,draws)
    samples = np.empty((draws, 3))
    for start in range(0, draws, _CHUNK):
        block = samples[start:start + _CHUNK]
        weights = all_weights[start:start+len(block)]
        resampled = np.zeros((len(block),panels[0].shape[1]),dtype=np.float64)
        for rng, n, scale, vectors, prob in strata:
            counts = _counts(rng, n, prob, len(block))
            # Unoptimized einsum keeps the contraction single-threaded without
            # changing the BLAS thread settings of the surrounding process.
            resampled += scale * np.einsum("ij,jk->ik", counts.astype(np.float64),
                                           vectors, optimize=False)
        resampled = resampled[:,inverse]
        block[:, 0] = resampled.sum(axis=1)
        block[:, 1] = np.einsum("ij,ij->i", weights, resampled)
        block[:, 2] = np.einsum("ij,j->i", weights, units)
    samples /= denominator * seeds
    return np.quantile(samples, [0.025, 0.975], axis=0, method="linear").T.tolist()


def compare(flags,target,baseline,cells,draws,seed,families=PRIMARY,scores=None):
    """Expand the four required families in this suite and retain all seed weights."""
    pairs,inverse = np.unique(np.column_stack([target,baseline]),axis=0,return_inverse=True)
    keep = np.isin(cells,families) if scores is not None else slice(None)
    unique,both = np.unique(pairs.ravel(),return_inverse=True)
    bits = np.unpackbits(flags[unique],axis=1,count=len(cells)).view(bool)[:,keep]
    a,b = both.reshape(-1,2).T
    result = contrast(bits[a],bits[b],cells[keep],draws,seed,inverse.ravel(),families)
    if scores is not None:
        by_cell = {}
        for c in CELLS:
            totals = np.asarray([row[c]["complete"] for row in scores],np.int64)
            gap = int((totals[target]-totals[baseline]).sum())
            by_cell[c] = gap / (len(target)*scores[0][c]["groups"])
            if c in families and by_cell[c]!=result["by_cell"][c]:
                raise ValueError("family gap mismatch")
        result["by_cell"] = by_cell
    return result


def contrast(target, baseline, cells, draws, seed, inverse=None, families=PRIMARY):
    """Compare aligned seed-by-pair outcomes, weighting new families equally."""
    target, baseline, cells = map(np.asarray, (target, baseline, cells))
    if inverse is None:
        inverse = np.arange(len(target))
    counts = np.bincount(inverse,minlength=len(target))
    if target.ndim != 2 or target.shape != baseline.shape or len(inverse) < 2:
        raise ValueError("expected two aligned seed-by-pair matrices with at least two seeds")
    if target.dtype != np.bool_ or baseline.dtype != np.bool_:
        raise ValueError("pair scores must be Boolean")
    if cells.shape != (target.shape[1],) or any(
            not isinstance(c, str) or c not in CELLS for c in cells):
        raise ValueError("expected one registered family per pair")
    for name, value, minimum in (("draws", draws, 1), ("seed", seed, 0)):
        if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or value < minimum:
            raise ValueError(f"{name} must be an integer >= {minimum}")

    ids = {c: np.flatnonzero(cells == c) for c in CELLS}
    if any(not len(ids[c]) for c in families):
        raise ValueError("missing primary family")
    # Avoid a dense difference matrix for the historical families. Differencing
    # each pair before resampling keeps wins and losses matched across methods.
    by_cell, panels = {}, {}
    for c, index in ids.items():
        if len(index):
            diff = np.subtract(target[:, index], baseline[:, index], dtype=np.int8)
            by_cell[c] = int(diff.sum(axis=1) @ counts)/(len(inverse)*len(index))
            if c in families:
                panels[c] = diff.T
    primary = [panels[c] for c in families]
    common = lcm(*(len(panel) for panel in primary))
    scales = [common // len(panel) for panel in primary]
    denominator = common * len(primary)
    total = denominator * len(inverse)
    if total > 2**53:
        raise ValueError("family sizes exceed the exact integer range of float64")
    units = sum(panel.sum(axis=0) * scale for panel, scale in zip(primary, scales))
    units = units[inverse]
    layout, crossed, seed_only = _intervals(primary, scales, units, denominator,
                                            int(draws), int(seed), inverse)
    target_sum = sum(int(target[:, ids[c]].sum(axis=1,dtype=np.int64) @ counts) * scale for c, scale in zip(families, scales))
    delta = int(units.sum())
    return {
        "targeted": target_sum / total, "baseline": (target_sum - delta) / total,
        "gain": delta / total, "by_cell": by_cell,
        "ci95": layout, "crossed95": crossed, "seed95": seed_only,
        "per_seed": (units / denominator).tolist(),
        "wins": int((units > 0).sum()), "ties": int((units == 0).sum()),
        "losses": int((units < 0).sum()),
        "only_targeted": sum(int((p == 1).sum(axis=0) @ counts) for p in primary),
        "only_baseline": sum(int((p == -1).sum(axis=0) @ counts) for p in primary),
        "leave_one_out": ((delta - units) / (total - denominator)).tolist(),
    }


def gate(r,primary=PRIMARY):
    """Apply the ceiling-aware gate and the historical all-seed test separately."""
    counts = [r[k] for k in ("wins", "ties", "losses")]
    if any(type(c) is not int or c < 0 for c in counts) or sum(counts) < 2:
        raise ValueError("invalid training-seed counts")
    if "per_seed" in r:
        gains = np.asarray(r["per_seed"], dtype=float)
        if (gains.ndim != 1 or not (np.abs(gains) <= 1).all() or
                counts != [int((gains > 0).sum()), int((gains == 0).sum()), int((gains < 0).sum())]):
            raise ValueError("training-seed counts disagree with paired gains")
    low, high = r["crossed95"]
    families = [r["by_cell"][c] for c in primary]
    if not -1 <= low <= high <= 1 or not all(-1 <= x <= 1 for x in families):
        raise ValueError("invalid family gap or crossed interval")
    wins, _, losses = counts
    n, informative = sum(counts), wins + losses
    share = wins / informative if informative else None
    win_lower = _lower95(wins, informative) if informative else None
    loss_upper = 1 - _lower95(n - losses, n)
    positive = low > 0 and min(families) > 0
    strict = positive and 5*wins >= 4*n
    consistent = (positive and 10*informative >= n and 5*wins >= 4*informative
                  and win_lower > .5 and loss_upper <= .05)
    return dict(consistent=bool(consistent), strict=bool(strict), informative=informative,
                win_share=share, loss_upper95=loss_upper, win_lower95=win_lower)
