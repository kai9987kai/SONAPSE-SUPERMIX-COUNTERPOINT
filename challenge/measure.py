"""Matched group scoring, independent layouts and paired uncertainty."""
import numpy as np

from .domain import trace

SHIFTS = ("chain", "interrupt", "transfer")
METRICS = ("successes", "complete", "correct", "unknown_correct", "unknown_total",
           "false_abstain", "tick_correct", "ticks")


class Batch:
    """One padded matrix of separate histories. No padding is ever scored."""
    def __init__(self, groups):
        self.cells = {}
        for c in dict.fromkeys(g["cell"] for g in groups):
            self.cells[c] = np.array([i for i, g in enumerate(groups) if g["cell"] == c])
        words = [w for g in groups for w in g["words"]]
        if len(words) != 2 * len(groups):
            raise ValueError("expected twins")
        self.end = np.array([len(w) - 1 for w in words])
        self.x = np.full((self.end.max()+1, len(words)), 8, np.uint8)
        self.y = np.zeros_like(self.x)
        for i, w in enumerate(words):
            self.x[:len(w), i] = w
            self.y[:len(w), i] = np.frombuffer(trace(w), dtype=np.uint8)
        self.active = np.arange(len(self.x))[:, None] <= self.end
        self.index = self.end, np.arange(len(words))
        self.truth = self.y[self.index].reshape(-1, 2)
        self.lengths = (self.end + 1).reshape(-1, 2)

    def score(self, rows):
        data = np.asarray(rows, dtype=np.uint8)
        s = np.zeros(len(self.end), dtype=np.uint8)
        pred = np.empty_like(self.x)
        for t, x in enumerate(self.x):
            s, pred[t] = data[s, x].T
        errors = (pred != self.y) & self.active
        first = np.where(errors.any(axis=0), errors.argmax(axis=0), -1).reshape(-1, 2)
        answers = pred[self.index].reshape(-1, 2)
        correct = answers == self.truth
        totals = np.stack((correct.all(1), (first == -1).all(1), correct.sum(1),
                           (correct & (self.truth == 3)).sum(1), (self.truth == 3).sum(1),
                           ((~correct) & (answers == 3)).sum(1),
                           ((~errors) & self.active).sum(0).reshape(-1, 2).sum(1),
                           self.lengths.sum(1)), axis=1)
        scores = {c: dict(groups=len(ids), **dict(zip(METRICS, totals[ids].sum(0).tolist())))
                  for c, ids in self.cells.items()}
        return scores, np.stack((answers, first), axis=2).tolist()

    def paired(self, cases, metric):
        array = np.asarray(cases)
        return ((array[:, :, 0] == self.truth) if metric == "successes" else
                (array[:, :, 1] == -1)).all(axis=1).astype(np.int8)


def selection(validation, config):
    scores = {}
    for arm in config["controls"]:
        rows = [scores_by_arm[arm] for scores_by_arm in validation.values()]
        cells = [r[c] for r in rows for c in ("id", "unknown")]
        denominator = sum(c["groups"] for c in cells)
        scores[arm] = [sum(c[metric] for c in cells) / denominator
                       for metric in ("complete", "successes")]
    return {"winner": max(scores, key=scores.get), "validation": scores, "seeds": validation}


def bootstrap(gains, strata, count, seed):
    """Stratified group bootstrap of paired gains, plus a crossed seed sensitivity."""
    rng = np.random.default_rng(seed)
    group, crossed = np.zeros(count), np.zeros(count)
    seeds = gains.shape[0]
    # The same seed weights apply to every composition. Layout indices are
    # resampled together across seeds, preserving paired method comparisons.
    weights = rng.multinomial(seeds, [1 / seeds]*seeds, size=count) / seeds
    for ids in strata:
        cell = gains[:, ids]
        for i in range(0, count, 200):
            n = min(count - i, 200)
            draws = rng.integers(len(ids), size=(n, len(ids)))
            means = cell[:, draws].mean(axis=2).T
            group[i:i+n] += means.mean(axis=1) / len(strata)
            crossed[i:i+n] += (weights[i:i+n] * means).sum(axis=1) / len(strata)
    return [np.quantile(sample, [.025, .975]).tolist() for sample in (group, crossed)]


def contrast(batch, pairs, comparator, metric, config):
    diffs = np.stack([row["targeted"][metric] - row[comparator][metric] for row in pairs])
    strata = [batch.cells[c] for c in SHIFTS]
    def ood(arr):
        return np.mean([arr[:, ids].mean(1) for ids in strata], axis=0)
    gains = ood(diffs)
    rate = lambda name: ood(np.stack([r[name][metric] for r in pairs]))
    target, baseline = rate("targeted"), rate(comparator)
    ci, crossed = bootstrap(diffs, strata, config["bootstrap"], config["bootstrap_seed"])
    average = float(gains.mean())
    changes = {k: float(diffs[:, v].mean()) for k, v in batch.cells.items()}
    gate = config["gate"]
    checks = {"gain": average + 1e-12 >= gate["gain"], "positive": ci[0] > 0,
              "absolute": float(target.mean()) + 1e-12 >= gate["absolute"],
              "id": changes["id"] + 1e-12 >= -gate["id_loss"],
              "unknown": changes["unknown"] + 1e-12 >= -gate["unknown_loss"]}
    return dict(comparator=comparator, metric=metric, gain=average, ci95=ci,
                crossed95=crossed, targeted=target.tolist(), baseline=baseline.tolist(),
                per_seed=gains.tolist(), by_cell=changes, checks=checks,
                leave_one_out=[float(np.delete(gains, i).mean()) for i in range(len(gains))],
                result="pass" if all(checks.values()) else "fail")
