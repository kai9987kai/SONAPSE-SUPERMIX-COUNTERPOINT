"""Paired gain in the three primary shifts, with layout and seed uncertainty."""
from math import lcm

import numpy as np


SHIFTS = ("chain", "interrupt", "transfer")
CELLS = SHIFTS + ("cascade", "id", "unknown")
_CHUNK = 256


def _pool(columns):
    """Compress identical vectors when drawing counts is cheaper than indices."""
    vectors, first, counts = np.unique(columns, axis=0, return_index=True,
                                       return_counts=True)
    if len(vectors) * 16 <= len(columns):
        # First appearance preserves the random draws when arms are swapped.
        order = np.argsort(first)
        return vectors[order].astype(np.float64), counts[order] / len(columns)
    return np.ascontiguousarray(columns, dtype=np.float64), None


def _counts(rng, n, probabilities, size):
    if probabilities is not None:
        return rng.multinomial(n, probabilities, size=size)
    # Dense case. Histogram n independent layout indices per replicate.
    indices = rng.integers(n, size=(size, n))
    indices += n * np.arange(size)[:, None]
    return np.bincount(indices.ravel(), minlength=n * size).reshape(size, n)


def _intervals(panels, scales, units, denominator, draws, seed):
    """Each panel has one row per layout and one column per training seed."""
    seed_stream, *streams = np.random.SeedSequence(seed).spawn(1 + len(panels))
    seed_rng = np.random.default_rng(seed_stream)
    strata = [(np.random.default_rng(stream), len(panel), scale, *_pool(panel))
              for stream, panel, scale in zip(streams, panels, scales)]
    seeds = len(units)
    seed_prob = np.full(seeds, 1 / seeds)
    samples = np.empty((draws, 3))
    for start in range(0, draws, _CHUNK):
        block = samples[start:start + _CHUNK]
        weights = seed_rng.multinomial(seeds, seed_prob, size=len(block))
        resampled = np.zeros_like(weights, dtype=np.float64)
        for rng, n, scale, vectors, prob in strata:
            counts = _counts(rng, n, prob, len(block))
            # Unoptimized einsum keeps the contraction single-threaded without
            # changing the BLAS thread settings of the surrounding process.
            resampled += scale * np.einsum("ij,jk->ik", counts.astype(np.float64),
                                           vectors, optimize=False)
        block[:, 0] = resampled.sum(axis=1)
        block[:, 1] = np.einsum("ij,ij->i", weights, resampled)
        block[:, 2] = np.einsum("ij,j->i", weights, units)
    samples /= denominator * seeds
    return np.quantile(samples, [0.025, 0.975], axis=0, method="linear").T.tolist()


def contrast(target, baseline, cells, draws, seed):
    """Contrast two aligned seed-by-pair Boolean score matrices for one metric.

    Each primary cell has weight 1/3. Wins, ties and losses count training seeds.
    Discordant counts enumerate individual seed-by-pair observations, unweighted.
    """
    target, baseline, cells = map(np.asarray, (target, baseline, cells))
    if target.ndim != 2 or target.shape != baseline.shape or len(target) < 2:
        raise ValueError("expected equal seed-by-pair matrices with at least two seeds")
    if target.dtype != np.bool_ or baseline.dtype != np.bool_:
        raise ValueError("paired scores must be Boolean")
    if cells.shape != (target.shape[1],) or any(
            not isinstance(c, str) or c not in CELLS for c in cells):
        raise ValueError("expected one recognized cell name per pair")
    for name, value, minimum in (("draws", draws, 1), ("seed", seed, 0)):
        if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or value < minimum:
            raise ValueError(f"{name} must be an integer >= {minimum}")

    ids = {c: np.flatnonzero(cells == c) for c in CELLS}
    if any(not len(ids[c]) for c in SHIFTS):
        raise ValueError("each primary shift must have at least one pair")
    delta = target.astype(np.int8) - baseline
    panels = [delta[:, ids[c]].T for c in SHIFTS]
    # A common denominator prevents a cancellation such as 1/3 + 1/6 - 1/2
    # from producing a spurious seed win or a positive lower interval bound.
    common = lcm(*(len(panel) for panel in panels))
    scales = [common // len(panel) for panel in panels]
    denominator = common * len(SHIFTS)
    total = denominator * len(target)
    if total > 2**53:
        raise ValueError("cell sizes exceed the exact integer range of float64")
    units = sum(panel.sum(axis=0) * scale for panel, scale in zip(panels, scales))
    ci, crossed, seed_ci = _intervals(panels, scales, units, denominator,
                                      int(draws), int(seed))

    def rate(scores):
        return sum(int(scores[:, ids[c]].sum()) * scale
                   for c, scale in zip(SHIFTS, scales)) / total

    return {
        "targeted": rate(target),
        "baseline": rate(baseline),
        "gain": int(units.sum()) / total,
        "ci95": ci,
        "crossed95": crossed,
        "seed95": seed_ci,
        "by_cell": {c: float(delta[:, idx].mean()) for c, idx in ids.items() if len(idx)},
        "per_seed": (units / denominator).tolist(),
        "wins": int(np.count_nonzero(units > 0)),
        "ties": int(np.count_nonzero(units == 0)),
        "losses": int(np.count_nonzero(units < 0)),
        "only_targeted": sum(int(np.count_nonzero(panel == 1)) for panel in panels),
        "only_baseline": sum(int(np.count_nonzero(panel == -1)) for panel in panels),
        "leave_one_out": ((units.sum() - units) / (total - denominator)).tolist(),
    }
