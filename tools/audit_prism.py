"""Read-only V7 audit including the two greedy controls and every scored tick."""
import argparse
from functools import lru_cache
import gzip
import json
from pathlib import Path
from random import Random
import sys

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import audit_horizon as prior
from tools.audit_focus import Panel
from tools.audit_frontier import ANCHORS, WORDS, _answers
from tools.audit_horizon import BUDGETS, FOCAL, WIDTH, Registry, replies, upper95
from tools.audit_pinpoint import compare, digest
from tools.audit_v2 import FAMILIAR, check, dataset, read, selection
from tools.verify_v2 import decode, product


ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ("handoff", "orbit", "occlusion", "residue")
CELLS = prior.CELLS + PRIMARY

ARMS = ("targeted", "peak", "entropy", "myopic", "random")
COMMON = {"scan": 76, "fixture": 76, "open": 76, "burst": 81, "static": 76, "shuffled": 81, "cold": 72}
PANELS = dict.fromkeys(COMMON, ARMS)
KEYS = (4, 5, 6, 8)


@lru_cache(maxsize=8)
def shuffled(seed, shared):
    excluded = set(shared)
    menu = [q for q in WORDS if q[:2] not in prior.STABLE and q not in excluded]
    Random(seed ^ 0x51A7).shuffle(menu)
    return tuple(menu)


def schedule(seed, panel):
    """Reconstruct the binding, initial observations and ordered menus at all 16 steps."""
    check(panel in PANELS, "unknown panel")
    binding = list(range(9))
    for e, command in zip(KEYS, Random(seed + 12449).sample(KEYS, len(KEYS))):
        binding[e] = command
    if COMMON[panel] == 76:
        rng = Random(seed)
        shared = ([(15, e, 0) for e in KEYS] if panel == "fixture" else
                  [(rng.choice((15, 16)), e, rng.randrange(2)) for e in KEYS])
    else:
        shared = []
        if panel != "cold":
            rng = Random(seed)
            for e in range(9):
                states = [s for s in range(18) if (s, e) not in prior.STABLE]
                shared.append((rng.choice(states), e, rng.randrange(3)))
    menu = shuffled(seed, tuple(shared))
    windows = [menu]*(2*max(BUDGETS))
    if panel in ("scan", "fixture", "burst", "open"):
        channels = Random(seed + 9183).sample(KEYS, len(KEYS))
        for i, e in enumerate(channels[:2]):
            if panel != "open":
                windows[2*i] = [q for q in menu if q[0] < 9 or q[2] != 2 or q[1] == e]
            windows[2*i+1] = [q for q in menu if q[0] >= 9 and q[2] == 2 and q[1] == e]
    return tuple(binding), shared, windows


class Predictor(prior.Predictor):
    """Extend the independent V6 predictor with exact finite-menu split rankings."""
    def __init__(self):
        super().__init__()
        # Answer names do not affect collision counts. Merge equivalent rankings
        # while retaining every coordinate separately for the eligibility check.
        classes = {}
        self.index = {q: classes.setdefault(tuple(sorted(part)), len(classes))
                      for q, part in self.votes.items()}
        self.parts = tuple(classes)

    @lru_cache(maxsize=4096)
    def collisions(self, mask):
        # Gini disagreement is maximal when squared group masses sum to a minimum.
        tiers = [(w, group & mask) for w, group in self.weights.items() if group & mask]
        leaders = max(tiers)[1]
        n = leaders.bit_count()
        mass = sum(w * group.bit_count() for w, group in tiers)
        peak, full = [], []
        for x, y, _ in self.parts:
            a = b = 0
            for w, group in tiers:
                a += w * (group & x).bit_count()
                b += w * (group & y).bit_count()
            score = a*a + b*b + (mass-a-b)**2
            full.append(score)
            i, j = (leaders & x).bit_count(), (leaders & y).bit_count()
            peak.append((i*i+j*j+(n-i-j)**2, score))
        return {"peak": (peak, min(peak)), "entropy": (full, min(full))}

    def first(self, mask, arm, menu, purchased):
        """Respect even a wholly uninformative window and its seeded tie order."""
        if arm == "random":
            return next(q for q in menu if q not in purchased)
        scores, goal = self.collisions(mask)[arm]
        best = winner = None
        for q in menu:
            if q not in purchased:
                loss = scores[self.index[q]]
                if loss == goal:
                    return q
                if best is None or loss < best:
                    best, winner = loss, q
        return winner


def questions(seed, panel, log, costs, seen, predictor):
    """Rebuild every controller from its own paid prefix, with no cross-arm evidence."""
    binding, shared, windows = schedule(seed, panel)
    common = _answers(ANCHORS, seen) + replies(shared, binding, seen)
    tag = f"{seed}/{panel}"
    check(log["bindings"] == list(binding), f"{tag} device binding")
    check(len(common) == COMMON[panel] and log["common"] == common, f"{tag} common transcript")
    check(set(log["arms"]) == set(ARMS), f"{tag} arm set")
    initial = predictor.all
    for q, (_, y) in zip(shared, common[len(ANCHORS):], strict=True):
        initial &= predictor.votes[q][y-1]
    check(initial > 0, f"{tag} inconsistent common evidence")
    tables, charges = {}, {str(b): {} for b in BUDGETS}
    all_allowed = set(windows[-1])
    distinct = {bytes(w) for w, _ in common}
    common_ticks = sum(len(w) for w, _ in common)
    for arm, data in log["arms"].items():
        name = f"{tag}/{arm}"
        order = list(map(tuple, data["order"]))
        check(len(order) == len(set(order)) == len(windows) and
              all(q in allowed for q, allowed in zip(order[:4], windows)) and
              set(order[4:]) <= all_allowed,
              f"{name} repeated purchase or outside window")
        paid = replies(order, binding, seen)
        check(data["labels"] == paid, f"{name} paid labels")
        mask, counts, purchased = initial, [initial.bit_count()], set()
        words, ticks = distinct.copy(), common_ticks
        for tick, (q, (word, y), allowed) in enumerate(zip(order, paid, windows, strict=True), 1):
            if arm == "random" or (arm in ("entropy", "peak") and counts[-1] > 1):
                first = predictor.first(mask, arm, allowed, purchased)
                check(q == first, f"{name}/{tick} wrong split or tie order")
            purchased.add(q)
            words.add(bytes(word))
            ticks += len(word)
            mask &= predictor.votes[q][y-1]
            counts.append(mask.bit_count())
            if tick % 2 == 0 and tick // 2 in BUDGETS:
                b = tick // 2
                charges[str(b)][arm] = dict(labels=len(common)+tick, unique=len(words), ticks=ticks)
                tables[b, arm] = predictor.table(predictor.choose(mask), binding)
        check(counts == data["remaining"], f"{name} candidate counts")
    check(costs == charges, f"{tag} label, unique word or tick charges")
    return tables


class Locked(Panel):
    """Evaluate archived programs one tick at a time on both histories of every pair."""
    def __init__(self, groups, n, seen):
        check(len(groups) == len(CELLS)*n and
              all(g["cell"] == CELLS[i//n] for i, g in enumerate(groups)), "locked order")
        self.cells, self.n = CELLS, n
        self.labels = np.empty((len(groups), 2), np.int8)
        self.lengths = np.empty_like(self.labels)
        # Pad with resets. Every verified controller emits zero at reset, so the
        # artificial suffix contributes no errors and no real tick is overwritten.
        self.x = np.full((127, 2*len(groups)), 12, np.uint8)
        self.y = np.zeros_like(self.x)
        for i, cell in enumerate(CELLS):
            block = slice(i*n, (i+1)*n)
            key = "unknown" if cell in ("partial", "vacancy", "occlusion") else cell
            subset = [dict(g, cell=key) for g in groups[block]]
            pairs = dataset(subset, n, (key,), seen)
            words, traces = zip(*(xy for _, pair in pairs for xy in pair))
            self.labels[block] = np.array([y[-1] for y in traces]).reshape(-1, 2)
            lengths = np.array(list(map(len, words)))
            check(lengths.max() <= 127 and (cell not in PRIMARY or lengths.min() >= 120),
                  "invalid history length")
            self.lengths[block] = lengths.reshape(-1, 2)
            for seq, dest, pad in ((words, self.x, b"\x0c"), (traces, self.y, b"\x00")):
                chunk = b"".join(x.ljust(127, pad) for x in seq)
                dest[:, 2*i*n:2*(i+1)*n] = np.frombuffer(chunk, np.uint8).reshape(-1, 127).T
        self.unknown = self.labels == 3

    def replay(self, program):
        table = np.frombuffer(program, np.uint8, offset=8).reshape(-1, 2)
        check((table[12::13, 1] == 0).all(), "unexpected reset output")
        move = 13 * table[:, 0]
        emit = table[:, 1].copy()
        offset = np.zeros(self.x.shape[1], np.uint8)
        pred = np.empty_like(self.x)
        for tick, events in enumerate(self.x):
            index = offset + events
            pred[tick] = emit[index]
            offset = move[index]
        wrong = pred != self.y
        terminal = pred[self.lengths.ravel()-1, np.arange(len(offset))].reshape(-1, 2)
        errors = wrong.sum(axis=0, dtype=np.int16).reshape(-1, 2)
        first = wrong.argmax(axis=0).reshape(-1, 2)
        first[errors == 0] = -1
        counts, flags = self.summary(terminal, first, errors)
        raw = np.stack((terminal, first), axis=2).astype(np.int8).tobytes()
        return raw, counts, flags


def archive(stream, panel, scores, tables):
    """Check the full first-error archive and all cell metrics, including tick counts."""
    n = panel.n * len(PRIMARY)
    counts = np.empty((len(scores), len(CELLS)), np.int64)
    bits = np.empty((len(scores), (n+7)//8), np.uint8)
    for i, (program, saved) in enumerate(zip(tables, scores, strict=True)):
        raw, totals, flags = panel.replay(program)
        check(stream.read(len(raw)) == raw, f"case record mismatch for table {i}")
        check(totals == saved, f"wrong counts for table {i}")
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


def gate(row):
    w, t, l = (row[k] for k in ("wins", "ties", "losses"))
    n, d = w+t+l, w+l
    loss = upper95(l, n)
    lower = 1 - upper95(l, d) if d else None
    positive = row["crossed95"][0] > 0 and all(row["by_cell"][c] > 0 for c in PRIMARY)
    return dict(strict=positive and w/n >= .8,
                consistent=positive and d/n >= .1 and w/d >= .8 and lower > .5 and loss <= .05,
                informative=d, win_share=w/d if d else None, loss_upper95=loss, win_lower95=lower)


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
    tests = {key: all(gates[b]["peak"][key] for b in FOCAL)
             for key in ("consistent", "strict")}
    passes = []
    for peer in {"peak", "random", winner}:
        row = points["1"][peer]
        passes.append(row["targeted"]+1e-12 >= .9 and row["gain"]+1e-12 >= .1 and
                      row["ci95"][0] > 0 and all(row["by_cell"][c]+1e-12 >= -.02 for c in FAMILIAR))
    tests["promotion"] = tests["consistent"] and all(passes)
    compare(saved, tests, panel)
    return dict(winner=winner, peak={b: gates[b]["peak"] for b in FOCAL}, **tests)


def registration(run):
    receipt = read(run / "receipt.json")
    files = {p.relative_to(run).as_posix(): digest(p) for p in run.rglob("*")
             if p.is_file() and p != run / "receipt.json" and not p.name.endswith(".tmp")}
    check(files == receipt["sha256"], "modified, missing or extra artifacts")
    start, freeze = read(run / "start.json"), read(ROOT / "configs/freeze-v7.json")
    cfg = start["config"]
    check(start["mode"] == "locked" and cfg["version"] == 7 and
          cfg == read(ROOT / "configs/prism-v7.json"), "not a registered v7 run")
    check(freeze["time"] <= start["started"] and freeze["files"] == start["files"],
          "registration mismatch")
    for path, expected in freeze["files"].items():
        check(digest(ROOT / path) == expected, f"modified source {path}")
    saved, acquisition = read(run / "selection.json"), read(run / "acquisition.json")
    check(acquisition["selection"] == files["selection.json"] and
          saved["time"] <= acquisition["time"], "unbound validation choice")
    ids = set(map(str, cfg["seeds"]))
    check(cfg["seeds"] == list(range(50001, 52049)) and cfg["locked"]["n"] == 5120 and
          tuple(cfg["budgets"]) == BUDGETS and tuple(map(str, cfg["focal"])) == FOCAL and
          cfg["primary"] == 1 and list(cfg["panels"]) == list(PANELS), "wrong design")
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


def exact_change(registry, group, tag):
    """Either keep Peak's entire table or solve every history of this device."""
    target = group["targeted"]
    if target == group["peak"]:
        return "unchanged"
    check(registry.exact[target], f"{tag} changed Peak without exact recovery")
    return "both_exact" if registry.exact[group["peak"]] else "repaired"


def slots(run, seeds, ids, registry, saved, validation, seen):
    ordered = list(map(str, seeds))
    check(set(ids) == set(PANELS) and all(set(index) == set(ordered) for index in ids.values()),
          "incomplete table index")
    predictor = Predictor()
    checks = {p: {b: dict(unchanged=0, repaired=0, both_exact=0) for b in FOCAL}
              for p in PANELS}
    held, cache = {p: [] for p in PANELS}, {}
    for seed, s in zip(seeds, ordered):
        folder = run / s
        log, costs = read(folder / "labels.json.gz"), read(folder / "costs.json")
        check(set(log) == set(costs) == set(PANELS), f"{s} panel set")
        raw = (folder / "models.bin").read_bytes()
        pos = 0
        for panel, arms in PANELS.items():
            tables = questions(seed, panel, log[panel], costs[panel], seen, predictor)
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
                    registry.bind(k, program, tables[b, arm])
                    if b == 1 and arm != "targeted":
                        if k not in cache:
                            cache[k] = validation.validation(program)
                        val[arm] = cache[k]
                if str(b) in FOCAL:
                    outcome = exact_change(registry, group, f"{s}/{panel}/{b}")
                    checks[panel][str(b)][outcome] += 1
            check(val == saved[panel]["seeds"][s], f"{s}/{panel} validation replay mismatch")
            held[panel].append(val)
        check(pos == len(raw), f"{s} trailing controller bytes")
    check(registry.used == len(registry.tables), "unreferenced table")
    winners = {p: selection(saved[p], held[p], arms[1:]) for p, arms in PANELS.items()}
    return winners, checks


def audit(run):
    cfg, saved, files = registration(run)
    check(product(decode((run / "reference.cpt").read_bytes())) == (18, []), "reference mismatch")
    seen = set()
    dataset(read(run / "development.json.gz"), cfg["development"]["n"], FAMILIAR, seen)
    validation = Panel(read(run / "validation.json.gz"), cfg["validation"]["n"], FAMILIAR, seen)
    locked = Locked(read(run / "locked.json.gz"), cfg["locked"]["n"], seen)
    ids = read(run / "ids.json")
    registry = Registry((run / "tables.bin").read_bytes(), read(run / "products.json"))
    winners, checks = slots(run, cfg["seeds"], ids, registry, saved, validation, seen)
    scores = read(run / "scores.json.gz")
    check(len(scores) == registry.used, "incorrect number of table scores")
    with gzip.open(run / "cases.gz", "rb") as stream:
        counts, bits = archive(stream, locked, scores, registry.tables)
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
                common_predictor_recomputed=True, peak_splits_checked=True,
                entropy_splits_checked=True, focal_same_or_exact=checks,
                intervals_recomputed=False, binomial_bounds_recomputed=True,
                locked_source="independent stepwise replay including tick accuracy")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v7")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.run), indent=2))
    except (ValueError, TypeError, KeyError, IndexError, OSError, EOFError) as error:
        parser.exit(1, f"v7 audit failed: {error}\n")
