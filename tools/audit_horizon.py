"""Independent read-only audit of the V6 paired replay experiment."""
import argparse
from functools import lru_cache
import gzip
from itertools import product as combinations
import json
from math import fsum
from pathlib import Path
from random import Random
import sys

import numpy as np

if __package__:
    from .audit_focus import Panel
    from .audit_frontier import ANCHORS, SIG, TREE, WORDS, _answers
    from .audit_pinpoint import CELLS as LEGACY, compare, digest
    from .audit_v2 import ACCESS, FAMILIAR, check, dataset, read, selection, truth
    from .verify_v2 import decode, product
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from audit_focus import Panel
    from audit_frontier import ANCHORS, SIG, TREE, WORDS, _answers
    from audit_pinpoint import CELLS as LEGACY, compare, digest
    from audit_v2 import ACCESS, FAMILIAR, check, dataset, read, selection, truth
    from verify_v2 import decode, product


ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ("mirror", "vacancy", "echo", "splice")
CELLS = LEGACY + PRIMARY
ARMS = ("targeted", "entropy", "previous", "peak", "random")
COMMON = {"calibration": 81, "shuffled": 81, "cold": 72, "standard": 153, "lean": 99}
PANELS = dict.fromkeys(COMMON, ARMS)
BUDGETS = (1, 2, 4, 8)
FOCAL = ("1", "2")
WIDTH = 476
STABLE = {key: t for key, t in TREE.items() if key[1] < 4}


def schedule(seed, panel):
    """Reconstruct the device binding, starting questions and seeded menu."""
    binding = list(range(9))
    if panel in ("shuffled", "cold"):
        keys = (4, 5, 6, 8)
        for e, new in zip(keys, Random(seed + 12449).sample(keys, 4)):
            binding[e] = new
    tree = TREE if panel in ("standard", "lean") else STABLE
    rng = Random(seed)
    shared, pool = [], []
    for event in range(9):
        states = [s for s in range(18) if (s, event) not in tree]
        if panel in ("standard", "lean"):
            rng.shuffle(states)
            shared.extend((states[0], event, j) for j in range(3))
            for s in states[1:7]:
                pool.append((s, event, rng.randrange(3)))
        elif panel != "cold":
            shared.append((rng.choice(states), event, rng.randrange(3)))
    if panel == "standard":
        rng.shuffle(pool)
        shared.extend(pool)
    known = set(shared)
    menu = [key for key in WORDS if key[:2] not in tree and key not in known]
    Random(seed ^ 0x51A7).shuffle(menu)
    return tuple(binding), shared, menu


def replies(questions, binding, seen):
    """Change precisely the device command. Setup and readout remain canonical."""
    output = []
    for s, e, j in questions:
        shown = WORDS[s, e, j]
        canonical = WORDS[s, binding[e], j]
        check(bytes(shown) not in seen and bytes(canonical) not in seen, "held-out probe")
        output.append([shown, truth(canonical)[-1]])
    return output


def elementary():
    """Derive the 12 maps directly from the three response channels in V5 order."""
    maps = [("identity", list(range(18)))]
    for j in range(3):
        for value in sorted({v[j] for v in SIG}):
            maps.append(("binary" if j == 2 else "write",
                         [SIG.index(v[:j]+[value]+v[j+1:]) for v in SIG]))
    for op in ("flip_b", "flip_a", "swap"):
        targets = []
        for a, b, flag in SIG:
            if flag == 2:
                if op == "swap":
                    a, b = b, a
                elif op == "flip_a" and a != 3:
                    a = 3-a
                elif op == "flip_b" and b != 3:
                    b = 3-b
            targets.append(SIG.index([a, b, 1]))
        maps.append(("swap" if op == "swap" else "invert", targets))
    return maps


class Predictor:
    """Bit sets of compatible programs, independent of the training implementation."""
    def __init__(self):
        kinds, maps = zip(*elementary())
        # The stable access edges and multi-event readout (0, 7, 9) are public.
        allowed = [[i for i, nxt in enumerate(maps) if all(
            nxt[s] == t for (s, e), t in STABLE.items() if e == event)]
            for event in range(9)]
        compatible = {(a, b) for a in allowed[0] for b in allowed[7] if all(
            SIG[maps[b][maps[a][s]]][0] == row[2] for s, row in enumerate(SIG))}
        allowed[7] = sorted({b for a, b in compatible})
        self.programs = [p for p in combinations(*allowed)
                         if len(set(p)) == 9 and (p[0], p[7]) in compatible]
        check(len(self.programs) == 840, "unexpected initial program count")
        self.all = (1 << len(self.programs))-1
        self.maps = maps
        self.weights = {}
        for i, p in enumerate(self.programs):
            operations = [kinds[r] for r in p]
            families = {"write" if op == "binary" else op for op in operations}
            mass = 4**(len(families) + (operations.count("binary") == 2))
            self.weights[mass] = self.weights.get(mass, 0) | (1 << i)
        # Store a bit set per possible answer to each (anchor, command, probe).
        signatures = np.asarray(SIG)[np.asarray(maps)[self.programs, :]]
        self.votes = {}
        for s, e, j in WORDS:
            ys = signatures[:, e, s, j]
            self.votes[s, e, j] = tuple(int.from_bytes(
                np.packbits(ys == y, bitorder="little"), "little") for y in (1, 2, 3))
        self.partitions = set(self.votes.values())
        self.anchored = self.all
        for (s, e), t in TREE.items():
            for j, y in enumerate(SIG[t]):
                self.anchored &= self.votes[s, e, j][y-1]
        check(self.anchored.bit_count() == 120, "unexpected anchored program count")

    @lru_cache(maxsize=4096)
    def gini_best(self, mask):
        # Every known or purchased coordinate is now constant. For a non-singleton,
        # maximizing Gini over the full cube is equivalent to using the remaining menu.
        def collision(partition):
            return sum(sum(w * (members & mask & branch).bit_count()
                           for w, members in self.weights.items())**2 for branch in partition)
        losses = {part: collision(part) for part in self.partitions}
        best = min(losses.values())
        return {part for part, loss in losses.items() if loss == best}

    def choose(self, mask):
        for mass in sorted(self.weights, reverse=True):
            candidates = mask & self.weights[mass]
            if candidates:
                return (candidates & -candidates).bit_length()-1
        raise ValueError("no compatible predictor")

    @lru_cache(maxsize=16384)
    def table(self, index, binding):
        """Reconstruct the full 476-byte deployed controller in canonical order."""
        program = self.programs[index]
        canonical = [program[binding.index(e)] for e in range(9)]
        raw = bytearray(b"CPT1\x12\x0d\x00\x00")
        for s, p in enumerate(ACCESS):
            for r in canonical:
                raw.extend((self.maps[r][s], 0))
            for q in (9, 10, 11):
                raw.extend((s, truth(p+[q])[-1]))
            raw.extend((0, 0))
        return bytes(raw)


def questions(seed, panel, log, costs, seen, predictor):
    """Reconstruct every deployed table strictly from each arm's own paid prefix."""
    binding, shared, menu = schedule(seed, panel)
    common = _answers(ANCHORS, seen) + replies(shared, binding, seen)
    tag = f"{seed}/{panel}"
    check(log["bindings"] == list(binding), f"{tag} device binding")
    check(len(common) == COMMON[panel] and log["common"] == common, f"{tag} common transcript")
    check(set(log["arms"]) == set(ARMS), f"{tag} arm set")
    initial = predictor.anchored if panel in ("standard", "lean") else predictor.all
    for q, (_, y) in zip(shared, common[len(ANCHORS):], strict=True):
        initial &= predictor.votes[q][y-1]
    check(initial > 0, f"{tag} inconsistent common evidence")
    allowed = set(menu)
    tables, charges = {}, {str(b): {} for b in BUDGETS}
    for arm, data in log["arms"].items():
        name = f"{tag}/{arm}"
        order = list(map(tuple, data["order"]))
        check(len(order) == len(set(order)) == 2*max(BUDGETS) and set(order) <= allowed,
              f"{name} repeated or ineligible purchase")
        if arm == "random":
            check(order == menu[:2*max(BUDGETS)], f"{name} shuffled coordinate order")
        paid = replies(order, binding, seen)
        check(data["labels"] == paid, f"{name} paid labels")
        mask, counts = initial, [initial.bit_count()]
        for tick, (q, (_, y)) in enumerate(zip(order, paid, strict=True), 1):
            if arm == "entropy" and counts[-1] > 1:
                best = predictor.gini_best(mask)
                first = next(x for x in menu if predictor.votes[x] in best)
                check(q == first, f"{name}/{tick} weighted Gini or tie order")
            mask &= predictor.votes[q][y-1]
            counts.append(mask.bit_count())
            if tick % 2 == 0 and tick // 2 in BUDGETS:
                b = tick // 2
                calls = [bytes(w) for w, _ in common + paid[:tick]]
                charges[str(b)][arm] = dict(labels=len(calls), unique=len(set(calls)),
                                            ticks=sum(map(len, calls)))
                tables[b, arm] = predictor.table(predictor.choose(mask), binding)
        check(counts == data["remaining"], f"{name} candidate counts")
    check(costs == charges, f"{tag} label, unique word or tick charges")
    return tables


class Locked(Panel):
    """Validate all families, including three with a missing terminal answer."""
    def __init__(self, groups, n, seen):
        check(len(groups) == len(CELLS)*n and
              all(g["cell"] == CELLS[i//n] for i, g in enumerate(groups)), "locked order")
        self.cells, self.n = CELLS, n
        self.labels = np.empty((len(groups), 2), np.int8)
        lengths = np.empty((len(groups), 2), int)
        for i, cell in enumerate(CELLS):
            block = slice(i*n, (i+1)*n)
            key = "unknown" if cell in ("partial", "vacancy") else cell
            subset = [dict(g, cell=key) for g in groups[block]]
            pairs = dataset(subset, n, (key,), seen)
            self.labels[block] = [[y[-1] for _, y in pair] for _, pair in pairs]
            lengths[block] = [[len(x) for x, _ in pair] for _, pair in pairs]
        check(lengths.max() <= 127 and lengths[-len(PRIMARY)*n:].min() >= 120,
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


@lru_cache(maxsize=512)
def upper95(x, n):
    """Invert the lower binomial tail, using mode-relative probability ratios."""
    if x == n:
        return 1.0
    left, right = 0., 1.
    for _ in range(56):
        p = (left + right) / 2
        if p == left or p == right:
            break
        mode = int((n+1)*p)
        terms = [0.]*(n+1)
        terms[mode] = 1.
        for k in range(mode, 0, -1):
            terms[k-1] = terms[k]*k/(n+1-k)*((1-p)/p)
        for k in range(mode, n):
            terms[k+1] = terms[k]*(n-k)/(k+1)*(p/(1-p))
        if fsum(terms[:x+1]) > .05*fsum(terms):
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
    tests = {key: all(gates[b]["entropy"][key] for b in FOCAL)
             for key in ("consistent", "strict")}
    passes = []
    for peer in {"entropy", "random", winner}:
        row = points["1"][peer]
        passes.append(row["targeted"]+1e-12 >= .9 and row["gain"]+1e-12 >= .1 and
                      row["ci95"][0] > 0 and all(row["by_cell"][c]+1e-12 >= -.02 for c in FAMILIAR))
    tests["promotion"] = tests["consistent"] and all(passes)
    compare(saved, tests, panel)
    return dict(winner=winner, entropy={b: gates[b]["entropy"] for b in FOCAL}, **tests)


def registration(run):
    receipt = read(run / "receipt.json")
    files = {p.relative_to(run).as_posix(): digest(p) for p in run.rglob("*")
             if p.is_file() and p != run / "receipt.json" and not p.name.endswith(".tmp")}
    check(files == receipt["sha256"], "modified, missing or extra artifacts")
    start, freeze = read(run / "start.json"), read(ROOT / "configs/freeze-v6.json")
    cfg = start["config"]
    check(start["mode"] == "locked" and cfg["version"] == 6 and
          cfg == read(ROOT / "configs/horizon-v6.json"), "not a registered v6 run")
    check(freeze["time"] <= start["started"] and freeze["files"] == start["files"],
          "registration mismatch")
    for path, expected in freeze["files"].items():
        check(digest(ROOT / path) == expected, f"modified source {path}")
    saved, acquisition = read(run / "selection.json"), read(run / "acquisition.json")
    check(acquisition["selection"] == files["selection.json"] and
          saved["time"] <= acquisition["time"], "unbound validation choice")
    ids = set(map(str, cfg["seeds"]))
    check(cfg["seeds"] == list(range(40001, 41025)) and cfg["locked"]["n"] == 4096 and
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


class Registry:
    """Bind each model slot to its checkpoint, global archive and paid MAP estimate."""
    def __init__(self, raw, products):
        check(len(raw) == WIDTH * len(products) > 0, "invalid controller archive size")
        self.tables = [raw[i:i+WIDTH] for i in range(0, len(raw), WIDTH)]
        check(len(set(self.tables)) == len(self.tables), "duplicate archived table")
        self.used = 0
        self.exact = np.empty(len(products), bool)
        for i, table in enumerate(self.tables):
            visited, witness = product(decode(table))
            check(dict(visited=visited, witness=witness) == products[i], f"product mismatch for table {i}")
            self.exact[i] = not witness

    def bind(self, index, program, predicted):
        check(type(index) is int and 0 <= index <= self.used and index < len(self.tables),
              "unexpected first occurrence of a table")
        check(self.tables[index] == program, f"incorrect bytes for table {index}")
        check(program == predicted, f"controller differs from common predictor for table {index}")
        if index == self.used:
            self.used += 1


def slots(run, seeds, ids, registry, saved, validation, seen):
    ordered = list(map(str, seeds))
    check(set(ids) == set(PANELS) and all(set(index) == set(ordered) for index in ids.values()),
          "incomplete table index")
    predictor = Predictor()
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
                common_predictor_recomputed=True, entropy_splits_checked=True,
                intervals_recomputed=False, binomial_bounds_recomputed=True,
                locked_source="archived terminal and first-error pairs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v6")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.run), indent=2))
    except (ValueError, TypeError, KeyError, IndexError, OSError, EOFError) as error:
        parser.exit(1, f"v6 audit failed: {error}\n")
