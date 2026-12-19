"""Read-only v5 evidence audit, independent of the campaign and learner."""
import argparse
import gzip
from hashlib import file_digest
import json
from math import comb, fsum
from pathlib import Path
from random import Random
import sys

import numpy as np

if __package__:
    from .audit_focus import CELLS as LEGACY, Panel, inspect
    from .audit_frontier import ANCHORS, TREE, WORDS, _answers
    from .audit_v2 import FAMILIAR, check, close, dataset, read, selection
    from .verify_v2 import decode, product
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from audit_focus import CELLS as LEGACY, Panel, inspect
    from audit_frontier import ANCHORS, TREE, WORDS, _answers
    from audit_v2 import FAMILIAR, check, close, dataset, read, selection
    from verify_v2 import decode, product


ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ("braid", "burst", "latch", "partial")
CELLS = LEGACY + PRIMARY
STANDARD = ("targeted", "matched", "previous", "refit", "entropy", "random", "steer",
            "weighted", "predictive")
PANELS = {"standard": STANDARD, "lean": STANDARD[:7]}
COMMON = {"standard": 153, "lean": 99}
BUDGETS = (1, 2, 4, 8)
FOCAL = ("1", "2")
WIDTH = 476


def questions(seed, panel, log, costs, seen):
    """Check the common schedule, remaining menu, all answers and nested costs."""
    rng = Random(seed)
    shared, pool, screen = [], [], {}
    for event in range(9):
        states = [s for s in range(18) if (s, event) not in TREE]
        rng.shuffle(states)
        shared.extend((states[0], event, j) for j in range(3))
        for s in states[1:7]:
            pool.append((s, event))
            screen[s, event] = rng.randrange(3)
    rng.shuffle(pool)
    if panel == "standard":
        shared.extend((s, e, screen[s, e]) for s, e in pool)
    common = ANCHORS + [WORDS[key] for key in shared]
    tag = f"{seed}/{panel}"
    check(len(common) == COMMON[panel] and log["common"] == _answers(common, seen),
          f"{tag} common transcript")
    arms = log["arms"]
    check(set(arms) == set(PANELS[panel]), f"{tag} arm set")
    check(arms["targeted"] == arms["steer"] and arms["matched"] == arms["refit"],
          f"{tag} unmatched fixed-query control")
    known = set(shared)
    menu = [key for key in WORDS if key[:2] not in TREE and key not in known]
    Random(seed ^ 0x51A7).shuffle(menu)
    allowed = set(menu)
    evidence, charges = {}, {str(b): {} for b in BUDGETS}
    for arm, data in arms.items():
        order = list(map(tuple, data["order"]))
        if arm == "predictive":
            check(order == pool[:max(BUDGETS)], f"{tag} shuffled edge order")
            order = [(s, e, j) for s, e in order for j in range(3) if j != screen[s, e]]
        if arm == "random":
            check(order == menu[:2*max(BUDGETS)], f"{tag} shuffled coordinate order")
        check(len(order) == len(set(order)) == 2*max(BUDGETS) and set(order) <= allowed,
              f"{tag}/{arm} repeated or ineligible purchase")
        paid = [WORDS[key] for key in order]
        check(data["labels"] == _answers(paid, seen), f"{tag}/{arm} paid labels")
        for b in BUDGETS:
            calls = [bytes(w) for w in common + paid[:2*b]]
            charges[str(b)][arm] = dict(labels=len(calls), unique=len(set(calls)),
                                        ticks=sum(map(len, calls)))
        labels = log["common"][len(ANCHORS):] + data["labels"]
        evidence[arm] = [(27*s+3*e+j, y) for (s, e, j), (_, y)
                         in zip(shared + order, labels, strict=True)]
    check(costs == charges, f"{tag} label, unique word or tick charges")
    return evidence


class Locked(Panel):
    """Use the independent v2 interpreter, including missing terminal labels."""
    def __init__(self, groups, n, seen):
        check(len(groups) == len(CELLS)*n and
              all(g["cell"] == CELLS[i//n] for i, g in enumerate(groups)), "locked order")
        # Both partial and unknown require exactly one known and one missing
        # terminal answer. Use the same reference check for both families.
        pairs = dataset(groups[:-n], n, CELLS[:-1], seen)
        partial = [dict(g, cell="unknown") for g in groups[-n:]]
        pairs.extend(dataset(partial, n, ("unknown",), seen))
        self.cells, self.n = CELLS, n
        self.labels = np.array([[y[-1] for _, y in pair] for _, pair in pairs], np.int8)
        lengths = np.array([[len(x) for x, _ in pair] for _, pair in pairs])
        check(lengths.max() <= 127 and lengths[-len(PRIMARY)*n:].min() >= 110,
              "invalid history length")
        self.lengths = lengths.astype(np.int8)
        self.unknown = self.labels == 3


def archive(stream, panel, scores):
    """Stream one raw case block per distinct table, preserving paired outcomes."""
    n = panel.n * len(PRIMARY)
    counts = np.empty((len(scores), len(CELLS)), np.int64)
    bits = np.empty((len(scores), (n+7)//8), np.uint8)
    width = len(panel.labels)*4
    for i, saved in enumerate(scores):
        raw = stream.read(width)
        check(len(raw) == width, f"truncated case block {i}")
        totals, flags = panel._record(raw)
        check(set(saved) == set(CELLS), f"missing family for table {i}")
        for cell, row in totals.items():
            actual = saved[cell]
            check(all(actual[k] == value for k, value in row.items()),
                  f"wrong counts for table {i}/{cell}")
            check(0 <= actual["tick_correct"] <= row["ticks"], f"invalid tick count {i}/{cell}")
        counts[i] = flags.sum(axis=1)
        bits[i] = np.packbits(flags[-len(PRIMARY):])
    check(not stream.read(1), "extra case blocks")
    return counts, bits


def estimates(pair_ids, counts, bits, exact, n):
    """Re-expand table IDs to the actual seed panel before comparing outcomes."""
    t, p = np.asarray(pair_ids).T
    seeds = len(t)
    limit = n * len(PRIMARY)
    totals = counts[:, -len(PRIMARY):].sum(axis=1)
    delta = totals[t] - totals[p]
    cells = (counts[t] - counts[p]).sum(axis=0) / (seeds*n)

    def signs(d):
        return dict(wins=int((d > 0).sum()), ties=int((d == 0).sum()), losses=int((d < 0).sum()))

    def discordances(a, b):
        return int(np.bitwise_count(bits[a] & ~bits[b]).sum())

    return dict(targeted=float(totals[t].mean()/limit), baseline=float(totals[p].mean()/limit),
                gain=float(delta.mean()/limit), by_cell=dict(zip(CELLS, cells.tolist())),
                per_seed=(delta/limit).tolist(),
                leave_one_out=((delta.sum()-delta)/((seeds-1)*limit)).tolist(),
                only_targeted=discordances(t, p), only_baseline=discordances(p, t),
                exact_counts=signs(exact[t].astype(int)-exact[p].astype(int)), **signs(delta))


def upper95(x, n):
    """Independent one-sided upper endpoint, solving the lower binomial tail."""
    if x == n:
        return 1.0
    coeff = [comb(n, k) for k in range(x+1)]
    left, right = 0., 1.
    for _ in range(56):
        p = (left + right) / 2
        tail = fsum(c * p**k * (1-p)**(n-k) for k, c in enumerate(coeff))
        if tail > .05:
            left = p
        else:
            right = p
    return (left + right) / 2


def gate(row):
    w, t, l = (row[k] for k in ("wins", "ties", "losses"))
    n, d = w+t+l, w+l
    loss = upper95(l, n)
    lower = 1 - upper95(l, d) if d else None
    positive = row["crossed95"][0] > 0 and all(row["by_cell"][c] > 0 for c in PRIMARY)
    return dict(strict=positive and w/n >= .8,
                consistent=positive and d/n >= .1 and w/d >= .8 and lower > .5 and loss <= .05,
                informative=d, win_share=w/d if d else None, loss_upper95=loss, win_lower95=lower)


def compare(doc, expected, label):
    """Strictly check discrete outcomes and allow roundoff on real-valued summaries."""
    for key, value in expected.items():
        if isinstance(value, float):
            close([doc[key]], [value], f"{label}/{key}")
        elif isinstance(value, list):
            close(doc[key], value, f"{label}/{key}")
        elif isinstance(value, dict):
            check(set(doc[key]) == set(value), f"{label}/{key} keys")
            compare(doc[key], value, f"{label}/{key}")
        else:
            check(type(doc[key]) is type(value) and doc[key] == value, f"{label}/{key} mismatch")


def decision(panel, ids, ordered, winner, counts, bits, exact, n, report, saved):
    peers = PANELS[panel][1:]
    check(set(report) == set(saved["gates"]) == set(FOCAL), "wrong comparison budgets")
    gates, points = {}, {}
    for b in FOCAL:
        check(set(report[b]) == set(saved["gates"][b]) == set(peers), "wrong comparators")
        gates[b], points[b] = {}, {}
        for peer in peers:
            label = f"{panel}/{b}/{peer}"
            pair_ids = [(ids[s][b]["targeted"], ids[s][b][peer]) for s in ordered]
            result = estimates(pair_ids, counts, bits, exact, n)
            doc = report[b][peer]
            check((doc["candidate"], doc["comparator"], doc["metric"]) ==
                  ("targeted", peer, "complete"), f"{label} mismatched contrast")
            compare(doc, result, label)
            for key in ("ci95", "seed95", "crossed95"):
                lo, hi = doc[key]
                check(-1 <= lo <= hi <= 1, f"{label} invalid {key}")
            result.update(ci95=doc["ci95"], crossed95=doc["crossed95"])
            points[b][peer], gates[b][peer] = result, gate(result)
            compare(saved["gates"][b][peer], gates[b][peer], label)
    tests = {key: all(gates[b]["matched"][key] for b in FOCAL)
             for key in ("consistent", "strict")}
    passes = []
    for peer in {"matched", "random", winner}:
        row = points["1"][peer]
        passes.append(row["targeted"]+1e-12 >= .9 and row["gain"]+1e-12 >= .1 and
                      row["ci95"][0] > 0 and all(row["by_cell"][c]+1e-12 >= -.02 for c in FAMILIAR))
    tests["promotion"] = tests["consistent"] and all(passes)
    compare(saved, tests, panel)
    return dict(winner=winner, matched={b: gates[b]["matched"] for b in FOCAL}, **tests)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def registration(run):
    receipt = read(run / "receipt.json")
    files = {p.relative_to(run).as_posix(): digest(p) for p in run.rglob("*")
             if p.is_file() and p != run / "receipt.json" and not p.name.endswith(".tmp")}
    check(files == receipt["sha256"], "modified, missing or extra artifacts")
    start, freeze = read(run / "start.json"), read(ROOT / "configs/freeze-v5.json")
    cfg = start["config"]
    check(start["mode"] == "locked" and cfg["version"] == 5 and
          cfg == read(ROOT / "configs/pinpoint-v5.json"), "not a registered v5 run")
    check(freeze["time"] <= start["started"] and freeze["files"] == start["files"],
          "registration mismatch")
    for path, expected in freeze["files"].items():
        check(digest(ROOT / path) == expected, f"modified source {path}")
    saved, acquisition = read(run / "selection.json"), read(run / "acquisition.json")
    check(acquisition["selection"] == files["selection.json"] and
          saved["time"] <= acquisition["time"], "unbound validation choice")
    ids = set(map(str, cfg["seeds"]))
    check(len(ids) == len(cfg["seeds"]) == 512 and tuple(cfg["budgets"]) == BUDGETS and
          tuple(map(str, cfg["focal"])) == FOCAL and cfg["primary"] == 1 and
          set(cfg["panels"]) == set(PANELS), "wrong design")
    for panel, arms in PANELS.items():
        spec = cfg["panels"][panel]
        check(tuple(spec["arms"]) == arms and spec["common"] == COMMON[panel] and
              set(saved[panel]["seeds"]) == ids, f"{panel} design mismatch")
    check(set(saved["checkpoints"]) == ids, "validation checkpoint set")
    for s in ids:
        cp = read(run / s / "checkpoint.json")
        expected = {k: files[f"{s}/{k}"] for k in ("costs.json", "labels.json.gz", "models.bin")}
        check(str(cp["seed"]) == s and cp["sha256"] == expected and
              start["started"] <= cp["time"] <= saved["time"] and
              saved["checkpoints"][s] == files[f"{s}/checkpoint.json"],
              f"{s} invalid checkpoint binding")
    return cfg, saved, len(files)


class Registry:
    """Bind every seed slot to its bytes, checking first-occurrence numbering."""
    def __init__(self, raw, products):
        check(len(raw) == WIDTH * len(products) > 0, "invalid controller archive size")
        self.tables = [raw[i:i+WIDTH] for i in range(0, len(raw), WIDTH)]
        check(len(set(self.tables)) == len(self.tables), "duplicate archived table")
        self.used = 0
        self.observed = []
        self.exact = np.empty(len(products), bool)
        for i, table in enumerate(self.tables):
            result, sig = inspect(table)
            check(result == products[i], f"product mismatch for table {i}")
            self.observed.append(sig)
            self.exact[i] = not result["witness"]

    def bind(self, index, program, evidence):
        check(type(index) is int and 0 <= index <= self.used and index < len(self.tables),
              "unexpected first occurrence of a table")
        check(self.tables[index] == program, f"incorrect bytes for table {index}")
        check(all(self.observed[index][k] == y for k, y in evidence),
              f"discarded paid evidence in table {index}")
        if index == self.used:
            self.used += 1


def slots(run, seeds, ids, registry, saved, validation, seen):
    ordered = list(map(str, seeds))
    check(set(ids) == set(PANELS) and all(set(index) == set(ordered) for index in ids.values()),
          "incomplete table index")
    held, cache = {p: [] for p in PANELS}, {}
    for seed, s in zip(seeds, ordered):
        folder = run / s
        log, costs = read(folder / "labels.json.gz"), read(folder / "costs.json")
        check(set(log) == set(costs) == set(PANELS), f"{s} panel set")
        check(log["lean"]["common"] == log["standard"]["common"][:99],
              f"{s} mismatched base questions")
        raw = (folder / "models.bin").read_bytes()
        pos = 0
        for panel, arms in PANELS.items():
            evidence = questions(seed, panel, log[panel], costs[panel], seen)
            index = ids[panel][s]
            check(set(index) == set(map(str, BUDGETS)), f"{s}/{panel} budget set")
            val = {}
            for b in BUDGETS:
                group = index[str(b)]
                check(set(group) == set(arms), f"{s}/{panel}/{b} arm set")
                for arm in arms:
                    k = group[arm]
                    program = raw[pos:pos+WIDTH]
                    pos += WIDTH
                    registry.bind(k, program, evidence[arm][:COMMON[panel]-len(ANCHORS)+2*b])
                    if b == 1 and arm != "targeted":
                        if k not in cache:
                            cache[k] = validation.validation(program)
                        val[arm] = cache[k]
            check(val == saved[panel]["seeds"][s], f"{s}/{panel} validation replay mismatch")
            held[panel].append(val)
        check(pos == len(raw), f"{s} trailing controller bytes")
    check(registry.used == len(registry.tables), "unreferenced table")
    return {p: selection(saved[p], held[p], arms[1:]) for p, arms in PANELS.items()}


def audit(run):
    cfg, saved, files = registration(run)
    check(product(decode((run / "reference.cpt").read_bytes())) == (18, []), "reference mismatch")
    seen = set()
    dataset(read(run / "development.json.gz"), cfg["development"]["n"], FAMILIAR, seen)
    validation = Panel(read(run / "validation.json.gz"), cfg["validation"]["n"], FAMILIAR, seen)
    locked = Locked(read(run / "locked.json.gz"), cfg["locked"]["n"], seen)
    ids = read(run / "ids.json")
    registry = Registry((run / "tables.bin").read_bytes(), read(run / "products.json"))
    winners = slots(run, cfg["seeds"], ids, registry, saved, validation, seen)
    scores = read(run / "scores.json.gz")
    check(len(scores) == registry.used, "incorrect number of table scores")
    with gzip.open(run / "cases.gz", "rb") as stream:
        counts, bits = archive(stream, locked, scores)
    controls = read(run / "controls.json")
    perfect, _ = locked.summary(locked.labels, np.full_like(locked.labels, -1),
                                np.zeros_like(locked.labels))
    check(controls == perfect and all(scores[i] == perfect for i in np.flatnonzero(registry.exact)),
          "reference or product-equivalent table scored below the ceiling")
    report, verdict = read(run / "contrast.json"), read(run / "decision.json")
    check(set(report) == set(verdict) == set(PANELS), "incorrect reported panels")
    ordered = list(map(str, cfg["seeds"]))
    panels = {p: decision(p, ids[p], ordered, winners[p], counts, bits, registry.exact,
                          locked.n, report[p], verdict[p]) for p in PANELS}
    per_seed = sum(map(len, PANELS.values()))
    return dict(files=files, seeds=len(ordered), distinct=registry.used,
                model_slots=len(ordered)*len(BUDGETS)*per_seed, locked_groups=len(locked.labels),
                validation_replays=len(ordered)*(per_seed-len(PANELS)), panels=panels,
                intervals_recomputed=False, binomial_bounds_recomputed=True,
                locked_source="archived terminal and first-error pairs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v5")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.run), indent=2))
    except (ValueError, TypeError, KeyError, IndexError, OSError, EOFError) as error:
        parser.exit(1, f"v5 audit failed: {error}\n")
