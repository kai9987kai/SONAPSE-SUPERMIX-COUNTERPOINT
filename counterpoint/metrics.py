"""Group-level evidence. Reused traces and seeds never increase independent n."""
from collections import defaultdict
import numpy as np

SHIFTS = ("interleave", "reset")


def evaluate(groups, outputs, teacher):
    counts, wins, records = {}, defaultdict(list), []
    cursor = 0
    for g in groups:
        n = len(g.words)
        actual = outputs[cursor:cursor + n]
        expected = teacher["oracle"][cursor:cursor + n]
        frozen = teacher["gru"][cursor:cursor + n]
        cursor += n
        row = counts.setdefault(g.cell, dict(groups=0, successes=0, correct=0, trials=0,
                                 abstain=0, ticks=0, tick_correct=0, teacher_agree=0,
                                 teacher_tick_agree=0, perfect_traces=0))
        win = all(y[-1] == p[-1] for y, p in zip(expected, actual, strict=True))
        row["groups"] += 1
        row["successes"] += int(win)
        wins[g.cell].append(int(win))
        record = []
        for y, p, t in zip(expected, actual, frozen, strict=True):
            row["correct"] += p[-1] == y[-1]
            row["trials"] += 1
            row["abstain"] += p[-1] == 3
            row["teacher_agree"] += p[-1] == t[-1]
            row["teacher_tick_agree"] += sum(a == b for a, b in zip(t, p, strict=True))
            row["ticks"] += len(y)
            errors = [i for i, (a, b) in enumerate(zip(y, p, strict=True)) if a != b]
            row["tick_correct"] += len(y) - len(errors)
            row["perfect_traces"] += not errors
            record.append([p[-1], errors[0] if errors else -1])
        records.append(record)
    if len(outputs) != cursor:
        raise ValueError("misaligned groups")
    return counts, dict(wins), records


def select(scores, config):
    eligible = {}
    for arm in config["compare"]:
        if any(item[arm]["bytes"] > 512 for item in scores):
            continue
        cells = [item[arm]["id"] for item in scores]
        eligible[arm] = [sum(c["successes"] / c["groups"] for c in cells) / len(cells),
                         sum(c["correct"] / c["trials"] for c in cells) / len(cells)]
    return {"comparator": max(eligible, key=eligible.get) if eligible else None,
            "validation": eligible, "by_seed": scores}


def inference(per_seed, comparator, config):
    if not comparator or len(per_seed) != len(config["seeds"]):
        return {"result": "inconclusive"}
    primary = config["primary"]
    def matrix(cell, method):
        return np.array([s[method][cell] for s in per_seed], dtype=float)

    def scores(method):
        return np.mean([matrix(c, method).mean(axis=1) for c in SHIFTS], axis=0)

    a, b = scores(primary), scores(comparator)
    diff = a - b
    id_diff = (matrix("id", primary) - matrix("id", comparator)).mean(axis=1)
    rng = np.random.default_rng(65471)
    boot = np.zeros(config["bootstrap"])
    for c in SHIFTS:
        group_effect = (matrix(c, primary) - matrix(c, comparator)).mean(axis=0)
        for i in range(0, len(boot), 500):
            part = boot[i:i+500]
            draws = rng.choice(group_effect, size=(len(part), len(group_effect)), replace=True)
            part += draws.mean(axis=1) / len(SHIFTS)
    ci = np.quantile(boot, [.025, .975], method="linear")
    gate = config["gate"]
    eps = 1e-12  # Only for inclusive cutoffs at round-off boundaries.
    checks = {"gain": diff.mean() >= gate["gain"] - eps, "interval": ci[0] > 0,
              "absolute": a.mean() >= gate["absolute"] - eps,
              "id": id_diff.mean() >= -gate["id_loss"] - eps}
    return {"result": "pass" if all(checks.values()) else "fail",
            "checks": {k: bool(v) for k, v in checks.items()}, "comparator": comparator,
            "targeted": a.tolist(), "baseline": b.tolist(), "differences": diff.tolist(),
            "mean_gain": float(diff.mean()), "ci95": ci.tolist(), "id_difference": id_diff.tolist(),
            "range": [float(diff.min()), float(diff.max())],
            "leave_one_seed_out": [float(np.delete(diff, i).mean()) for i in range(len(diff))]}
