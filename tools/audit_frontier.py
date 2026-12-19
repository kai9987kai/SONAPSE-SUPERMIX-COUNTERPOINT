"""Read-only v3 audit of charged evidence and independent primary tick replay."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys

import numpy as np

if __package__:
    from .audit_v2 import (ACCESS, PROBES, FAMILIAR, SHIFTS, check, close, dataset, read,
                           selection, truth)
    from .verify_v2 import decode, product
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from audit_v2 import (ACCESS, PROBES, FAMILIAR, SHIFTS, check, close, dataset, read,
                          selection, truth)
    from verify_v2 import decode, product


ROOT = Path(__file__).resolve().parents[1]
CELLS = FAMILIAR + SHIFTS + ("cascade",)
EDGE = {"predictive", "previous", "shortest", "adaptive", "coverage", "paired"}
SINGLE = {"targeted", "random", "uncertainty", "weighted", "prior"}
TREE = {(ACCESS.index(p[:-1]), p[-1]): i for i, p in enumerate(ACCESS) if p}
SIG = [[truth(p + q)[-1] for q in PROBES] for p in ACCESS]
ANCHORS = [p + q for p in ACCESS for q in PROBES + [[11]]]
WORDS = {(s, e, j): p + [e] + q for s, p in enumerate(ACCESS)
         for e in range(9) for j, q in enumerate(PROBES)}


def _answers(words, seen):
    check(not any(bytes(w) in seen for w in words), "held-out history used in training")
    return [[w, truth(w)[-1]] for w in words]


def questions(seed, log, budgets, arms, seen):
    """Reconstruct common/random schedules and check every paid word and reply."""
    rng = Random(seed)
    base, pool, screen = [], [], {}
    for e in range(9):
        eligible = [s for s in range(18) if (s, e) not in TREE]
        rng.shuffle(eligible)
        base.extend((eligible[0], e, j) for j in range(3))
        for s in eligible[1:7]:
            pool.append((s, e))
            screen[s, e] = rng.randrange(3)
    rng.shuffle(pool)
    shared = base + [(s, e, screen[s, e]) for s, e in pool]
    common = ANCHORS + [WORDS[key] for key in shared]
    check(len(common) == 153 and log["common"] == _answers(common, seen),
          f"{seed} common questions or labels")
    check(set(log["arms"]) == set(arms), f"{seed} acquisition arms")
    allowed = [key for key in WORDS if key[:2] not in TREE and key not in shared]
    Random(seed ^ 0x51A7).shuffle(allowed)
    limit = max(budgets)
    evidence, costs = {}, {str(b): {} for b in budgets}
    for arm in arms:
        name = f"{seed}/{arm}"
        data = log["arms"][arm]
        order = list(map(tuple, data["order"]))
        if arm in EDGE:
            check(len(order) == len(set(order)) == limit and set(order) <= screen.keys(),
                  f"{name} invalid edge schedule")
            if arm == "predictive":
                check(order == pool[:limit], f"{name} predictive shuffle")
            asked = [(s, e, j) for s, e in order for j in range(3) if j != screen[s, e]]
        else:
            asked = order
            if arm in ("random", "prior"):
                check(asked == allowed[:2*limit], f"{name} random shuffle")
        check(len(asked) == len(set(asked)) == 2*limit and set(asked) <= set(allowed),
              f"{name} invalid paid coordinates")
        paid = [WORDS[key] for key in asked]
        check(data["labels"] == _answers(paid, seen), f"{name} paid words or labels")
        for b in budgets:
            calls = [bytes(w) for w in common + paid[:2*b]]
            costs[str(b)][arm] = dict(labels=len(calls), unique=len(set(calls)),
                                      ticks=sum(map(len, calls)))
        # Each earlier model can use only a prefix of this acquisition path.
        evidence[arm] = [(key, truth(WORDS[key])[-1]) for key in shared + asked]
    return evidence, costs


def check_model(rows, evidence, budget, name):
    """Recorded successor coordinates must survive completion at every budget."""
    for (s, e), t in TREE.items():
        check(rows[s][e] == (t, 0), f"{name} access tree")
    for s, p in enumerate(ACCESS):
        check(all(rows[s][e][1] == 0 for e in range(9)), f"{name} extra output")
        check(all(rows[s][e] == (s, truth(p + [e])[-1]) for e in (9, 10, 11)),
              f"{name} query semantics")
    for (s, e, j), y in evidence[:81 + 2*budget]:
        check(SIG[rows[s][e][0]][j] == y, f"{name} discarded response {(s, e, j)}")


class Replay:
    """Run each distinct primary program one tick at a time across all histories."""
    def __init__(self, groups, n, seen):
        cases = dataset(groups, n, CELLS, seen)
        check(all(c == CELLS[i // n] for i, (c, _) in enumerate(cases)), "cell order")
        words, answers = zip(*(pair for _, twins in cases for pair in twins))
        ends = np.array([len(w) - 1 for w in words])
        width = int(ends.max()) + 1
        check(width <= 127, "case index overflow")

        def pad(seq):
            data = b"".join(x.ljust(width, b"\x00") for x in seq)
            return np.frombuffer(data, np.uint8).reshape(-1, width).T.copy()

        self.x, self.y = pad(words), pad(answers)
        self.valid = np.arange(width)[:, None] <= ends
        self.last = ends, np.arange(len(words))
        self.labels = self.y[self.last].reshape(-1, 2)
        self.lengths = (ends + 1).reshape(-1, 2)
        self.n = n
        self.cache = {}

    def run(self, program, rows):
        if program not in self.cache:
            table = np.array(rows, np.uint8).reshape(-1, 2)
            state = np.zeros(self.x.shape[1], np.uint8)
            pred = np.empty_like(self.x)
            for i, events in enumerate(self.x):
                # Largest index is 13 * 17 + 12 = 233.
                index = 13 * state + events
                state = table[index, 0]
                pred[i] = table[index, 1]
            wrong = (pred != self.y) & self.valid
            first = np.where(wrong.any(axis=0), wrong.argmax(axis=0), -1)
            records = np.column_stack((pred[self.last], first)).reshape(-1, 2, 2)
            errors = wrong.sum(axis=0).reshape(-1, 2)
            self.cache[program] = records.astype(np.int8), errors
        return self.cache[program]

    def totals(self, record, scores, errors, name):
        answers, first = record[:, :, 0], record[:, :, 1]
        correct = answers == self.labels
        check(answers.min() >= 0 and answers.max() <= 3 and first.min() >= -1 and
              (first < self.lengths).all() and not ((first == -1) & ~correct).any() and
              not ((first == self.lengths - 1) & correct).any(), f"{name} malformed record")
        complete = (first == -1).all(axis=1)
        unknown = self.labels == 3
        metrics = dict(complete=complete, successes=correct.all(axis=1), correct=correct,
                       unknown_total=unknown, unknown_correct=unknown & correct,
                       false_abstain=(answers == 3) & ~unknown, ticks=self.lengths)
        if errors is not None:
            metrics["tick_correct"] = self.lengths - errors
        check(set(scores) == set(CELLS) and all(row["groups"] == self.n for row in scores.values()),
              f"{name} cell counts")
        for key, values in metrics.items():
            counts = values.reshape(len(CELLS), -1).sum(axis=1).tolist()
            check(counts == [scores[c][key] for c in CELLS], f"{name} wrong {key}")
        return complete


def point_estimates(panels, peer, saved):
    """All six cells have the same size. Only the three shifts enter the mean."""
    check((saved["candidate"], saved["comparator"], saved["metric"]) ==
          ("targeted", peer, "complete"), "wrong primary contrast")
    target, baseline = (np.array([p[a] for p in panels], np.int8) for a in ("targeted", peer))
    seeds = len(target)
    delta = (target - baseline).reshape(seeds, len(CELLS), -1)
    primary = [CELLS.index(c) for c in SHIFTS]
    gains = delta[:, primary, :].reshape(seeds, -1)
    sums = gains.sum(axis=1)
    per_seed = sums / gains.shape[1]
    close(saved["per_seed"], per_seed, "per-seed gain")
    close(saved["leave_one_out"], [(per_seed.sum()-x) / (seeds-1) for x in per_seed],
          "leave-one-out gain")
    shifts = delta.mean(axis=(0, 2)).tolist()
    close([saved["by_cell"][c] for c in CELLS], shifts, "by-cell gain")
    points = {"targeted": float(target.reshape(delta.shape)[:, primary].mean()),
              "baseline": float(baseline.reshape(delta.shape)[:, primary].mean()),
              "gain": float(gains.mean())}
    close([saved[k] for k in points], list(points.values()), "primary point estimates")
    counts = dict(wins=int((sums > 0).sum()), ties=int((sums == 0).sum()),
                  losses=int((sums < 0).sum()), only_targeted=int((gains > 0).sum()),
                  only_baseline=int((gains < 0).sum()))
    check(all(saved[k] == v for k, v in counts.items()), "primary win or discordance counts")
    return {**points, **counts, "by_cell": dict(zip(CELLS, shifts))}


def decision(cfg, estimates, report):
    """Reapply the gates using independent counts and archived interval endpoints."""
    gate = cfg["gate"]
    consistent, passes = {}, []
    for name, row in estimates.items():
        for interval in ("ci95", "seed95", "crossed95"):
            lower, upper = report[name][interval]
            check(-1 <= lower <= upper <= 1, f"{name} invalid {interval}")
        if name in ("primary", "pool"):
            consistent[name] = (row["wins"] / len(cfg["seeds"]) >= gate["win_rate"] and
                                min(row["by_cell"][c] for c in SHIFTS) > 0 and
                                report[name]["crossed95"][0] > 0)
        passes.append(row["targeted"] + 1e-12 >= gate["absolute"] and
                      row["gain"] + 1e-12 >= gate["gain"] and report[name]["ci95"][0] > 0 and
                      all(row["by_cell"][c] + 1e-12 >= -gate["loss"] for c in FAMILIAR))
    both = all(consistent.values())
    return dict(consistent=both, by_design=consistent, promotion=both and all(passes))


def registration(run, hashes):
    """Trace the held-out acquisition record back to training and protocol files."""
    start = read(run / "start.json")
    freeze = read(ROOT / "configs/freeze-v3.json")
    cfg = start["config"]
    check(start["mode"] == "locked" and cfg["version"] == 3 and
          cfg == read(ROOT / "configs/frontier-v3.json"), "expected registered v3 run")
    check(freeze["time"] <= start["started"] and freeze["files"] == start["files"],
          "registration mismatch")
    for path, expected in freeze["files"].items():
        check(sha256((ROOT / path).read_bytes()).hexdigest() == expected,
              f"modified registered source {path}")
    saved, acquisition = read(run / "selection.json"), read(run / "acquisition.json")
    check(acquisition["selection"] == hashes["selection.json"] and
          saved["time"] <= acquisition["time"], "validation binding")
    ids = list(map(str, cfg["seeds"]))
    check(set(ids) == set(saved["seeds"]) == set(saved["checkpoints"]), "validation seeds")
    for s in ids:
        cp = read(run / s / "checkpoint.json")
        expected = {k: hashes[f"{s}/{k}"] for k in ("costs.json", "models.bin", "labels.json.gz")}
        check(str(cp["seed"]) == s and cp["sha256"] == expected and
              start["started"] <= cp["time"] <= saved["time"] and
              saved["checkpoints"][s] == hashes[f"{s}/checkpoint.json"],
              f"missing or modified training checkpoint {s}")
    controls = [a for a in cfg["arms"] if a != "targeted"]
    winner = selection(saved, [saved["seeds"][s] for s in ids], controls)
    check(read(run / "contrast.json")["strongest"]["comparator"] == winner,
          "validation winner differs from reported comparator")
    return cfg, winner


def audit(run):
    hashes = read(run / "receipt.json")["sha256"]
    files = {p.relative_to(run).as_posix(): sha256(p.read_bytes()).hexdigest()
             for p in run.rglob("*") if p.is_file() and p != run / "receipt.json"
             and p.suffix != ".tmp"}
    check(hashes == files, "missing, extra or modified run files")
    cfg, winner = registration(run, hashes)
    peers = dict(primary="predictive", pool="random", strongest=winner)
    audited = {"targeted", *peers.values()}
    seeds, budgets, arms = cfg["seeds"], cfg["budgets"], cfg["arms"]
    check(len(seeds) == len(set(seeds)) >= 2 and budgets == [4, 8, 16, 32] and
          cfg["primary"] == 16 and 476 <= cfg["gate"]["bytes"] and
          len(arms) == len(set(arms)) and set(arms) == EDGE | SINGLE,
          "wrong experimental design")
    check(product(decode((run / "reference.cpt").read_bytes())) == (18, []), "reference mismatch")
    seen = set()
    for split in ("development", "validation"):
        dataset(read(run / f"{split}.json.gz"), cfg[split]["n"], FAMILIAR, seen)
    groups = read(run / "locked.json.gz")
    replay = Replay(groups, cfg["locked"]["n"], seen)
    scores = read(run / "scores.json")
    check(set(scores) == set(map(str, seeds)), "wrong seed set")
    shape = len(budgets), len(arms)
    panels = []
    for seed in seeds:
        folder = run / str(seed)
        evidence, costs = questions(seed, read(folder / "labels.json.gz"), budgets, arms, seen)
        check(costs == read(folder / "costs.json"), f"{seed} incorrect charges")
        models = np.frombuffer((folder / "models.bin").read_bytes(), np.uint8).reshape(*shape, 476)
        raw = gzip.decompress((folder / "cases.gz").read_bytes())
        cases = np.frombuffer(raw, np.int8).reshape(*shape, len(groups), 2, 2)
        table = scores[str(seed)]
        check(set(table) == set(map(str, budgets)), f"{seed} budget set")
        primary = {}
        for i, budget in enumerate(budgets):
            check(set(table[str(budget)]) == set(arms), f"{seed}/{budget} arm set")
            for j, arm in enumerate(arms):
                name = f"{seed}/{budget}/{arm}"
                program = models[i, j].tobytes()
                rows = decode(program)
                check_model(rows, evidence[arm], budget, name)
                errors = None
                if budget == cfg["primary"] and arm in audited:
                    records, errors = replay.run(program, rows)
                    check(np.array_equal(records, cases[i, j]), f"{name} replay mismatch")
                flags = replay.totals(cases[i, j], table[str(budget)][arm], errors, name)
                if errors is not None:
                    primary[arm] = flags
        panels.append(primary)
    report = read(run / "contrast.json")
    points = {key: point_estimates(panels, peer, report[key]) for key, peer in peers.items()}
    result = decision(cfg, points, report)
    check(result == read(run / "decision.json"), "wrong consistency or promotion decision")
    return dict(files=len(hashes), seeds=len(seeds), locked_groups=len(groups),
                programs_checked=len(seeds)*len(budgets)*len(arms),
                charges_by_budget={str(b): 153 + 2*b for b in budgets},
                primary_arms=sorted(audited), primary_replays=len(seeds)*len(audited),
                distinct_primary=len(replay.cache), winner=winner, **points,
                decision=result, intervals_recomputed=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v3")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.run), indent=2))
    except (ValueError, TypeError, KeyError, IndexError, OSError, EOFError) as error:
        parser.exit(1, f"v3 audit failed: {error}\n")
