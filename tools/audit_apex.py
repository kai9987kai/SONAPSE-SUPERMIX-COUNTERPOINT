"""Read-only V8 audit of every purchase, deployment and held-out history."""
import argparse
from functools import lru_cache
import gzip
from itertools import product as combinations
import json
from pathlib import Path
from random import Random
import sys

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import audit_prism as v7
from tools.audit_focus import Panel
from tools.audit_frontier import ANCHORS, SIG, WORDS, _answers
from tools.audit_horizon import BUDGETS, FOCAL, STABLE, WIDTH, Registry, upper95
from tools.audit_pinpoint import compare, digest
from tools.audit_v2 import FAMILIAR, check, dataset, read, selection, truth
from tools.verify_v2 import decode, product


ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ("crossing", "veto", "shadow", "detour")
CELLS = v7.CELLS + PRIMARY

ARMS = ("targeted", "myopic", "local", "peak", "entropy", "random")
STRUCTURED = ("ring", "tile", "paired", "stress")
COMMON = {**dict.fromkeys(STRUCTURED, 72), **v7.COMMON}
PANELS = dict.fromkeys(COMMON, ARMS)
KEYS = (4, 5, 6, 8)
_terminal = {q: truth(w)[-1] for q, w in WORDS.items()}
_bytes = {q: bytes(w) for q, w in WORDS.items()}
_common = _answers(ANCHORS, set())
_anchor_words = {bytes(w) for w in ANCHORS}
_upper = lru_cache(maxsize=512)(upper95)


def replies(questions, binding, seen):
    """Use a cached independent reference only after checking both command strings."""
    answers = []
    for q in questions:
        s, e, j = q
        canonical = s, binding[e], j
        check(_bytes[q] not in seen and _bytes[canonical] not in seen, "held-out probe")
        answers.append([WORDS[q], _terminal[canonical]])
    return answers


def layout(seed, panel):
    return Random(seed + 227411).sample(KEYS, 4) if panel in STRUCTURED else []


def possibilities(panel, order):
    """Four mountings of a public drawing, with no knowledge of the installed key."""
    check(panel in STRUCTURED and tuple(sorted(order)) == KEYS, "bad connector")
    for z in range(4):
        if panel in ("ring", "stress"):
            commands = KEYS[z:] + KEYS[:z]
        elif panel == "tile":
            # Reflect columns for odd z, then rows for the upper two z.
            grid = [KEYS[:2], KEYS[2:]]
            if z % 2:
                grid = [row[::-1] for row in grid]
            if z >= 2:
                grid.reverse()
            commands = grid[0] + grid[1]
        else:
            left = KEYS[:2][::-1] if z % 2 else KEYS[:2]
            right = KEYS[2:][::-1] if z >= 2 else KEYS[2:]
            commands = left + right
        key = list(range(9))
        for socket, command in zip(order, commands, strict=True):
            key[socket] = command
        yield tuple(key)


def schedule(seed, panel):
    check(panel in PANELS, "unknown panel")
    if panel not in STRUCTURED:
        return v7.schedule(seed, panel)
    binding, shared, windows = v7.schedule(seed, "cold")
    if panel != "stress":
        mounts = list(possibilities(panel, layout(seed, panel)))
        binding = Random(seed + 310513).choice(mounts)
    return binding, shared, windows


def split(mask, groups):
    return tuple(sorted(mask & x for x in groups if x & mask))


def flags(mask):
    while mask:
        low = mask & -mask
        yield low
        mask ^= low


class Fallback:
    """Independent sparse-rule Gini check once there is a single complete program."""
    def __init__(self):
        # All unguarded and guarded signed permutations with four latch updates.
        # Construct directly as maps on the observed response triples.
        inverse = {1: 2, 2: 1, 3: 3}
        source = tuple(map(tuple, SIG))
        masses = {}
        for swap, neg_a, neg_b, guard, flag in combinations(
                range(2), range(2), range(2), (0, 1, 2), range(4)):
            rows = []
            for a, b, f in source:
                if guard in (0, f):
                    if swap:
                        a, b = b, a
                    if neg_a:
                        a = inverse[a]
                    if neg_b:
                        b = inverse[b]
                rows.append((a, b, (f, 3-f, 1, 2)[flag]))
            rule = tuple(rows)
            masses[rule] = max(masses.get(rule, 0), 4 if guard else 1)
        for j, column in enumerate(zip(*source)):
            for value in set(column):
                masses[tuple(r[:j]+(value,)+r[j+1:] for r in source)] = 16
        masses[source] = 64
        for rule in masses:
            changed = {(f, h) for (a, b, f), (x, y, h) in zip(source, rule)
                       if (a, b) != (x, y)}
            if len(changed) == 1 and len({r[2] for r in rule}) == 1:
                before, after = next(iter(changed))
                if before != after:
                    masses[rule] *= 4
        self.weights = tuple(masses.values())
        tiers = {}
        for i, w in enumerate(self.weights):
            tiers[w] = tiers.get(w, 0) | (1 << i)
        self.tiers = tuple(tiers.items())
        self.codes = {}
        for s in range(len(SIG)):
            for j in range(3):
                parts = [0, 0, 0]
                for i, rule in enumerate(masses):
                    parts[rule[s][j]-1] |= 1 << i
                self.codes[s, j] = tuple(parts)
        base = [(1 << len(masses))-1]*9
        for (s, e), t in STABLE.items():
            for j, y in enumerate(SIG[t]):
                base[e] &= self.codes[s, j][y-1]
        self.base = tuple(base)

    @lru_cache(maxsize=4096)
    def gini(self, mask):
        groups = [(weight, subset & mask) for weight, subset in self.tiers if subset & mask]
        total = sum(w * g.bit_count() for w, g in groups)
        check(total, "incompatible fallback observations")
        scores = []
        for part in self.codes.values():
            a = b = 0
            for weight, g in groups:
                a += weight * (g & part[0]).bit_count()
                b += weight * (g & part[1]).bit_count()
            scores.append(round(1 - (a*a + b*b + (total-a-b)**2) / (total*total), 12))
        return scores, max(scores)

    def first(self, candidates, menu, purchased):
        scores = [self.gini(m) for m in candidates]
        goal = max(x[1] for x in scores)
        best = -1
        for q in menu:
            if q in purchased:
                continue
            s, e, j = q
            gain = scores[e][0][3*s+j]
            if gain == goal:
                return q
            if gain > best:
                best, choice = gain, q
        return choice


class Predictor(v7.Predictor):
    """Independent V5 predictor with exact enumeration of adaptive questions."""
    def __init__(self):
        super().__init__()
        self.top = self.weights[max(self.weights)]
        self.fallback = Fallback()
        # Match every leading program to its wiring by the independent elementary
        # map identities, then verify all 24 matches via reachable products.
        self.wirings = {}
        for bit in flags(self.top):
            i = bit.bit_length()-1
            key = list(range(9))
            for socket in KEYS:
                key[socket] = {0: 8, 7: 5, 8: 4, 11: 6}[self.programs[i][socket]]
            check(not product(decode(self.table(i, tuple(key))))[1], "wrong leader binding")
            self.wirings[tuple(key)] = bit
        check(len(self.wirings) == self.top.bit_count() == 24, "missing leading layout")

    def menu(self, window):
        """Retain the first question for each distinct full answer partition."""
        out = {}
        for q in window:
            out.setdefault(self.index[q], q)
        return out

    @lru_cache(maxsize=8192)
    def outcomes(self, leaders):
        return tuple(split(leaders, partition) for partition in self.parts)

    @lru_cache(maxsize=16384)
    def one(self, leaders, support, second):
        """Recoverable assignments after a single unit, indexed by first question."""
        values = {}
        for blocks in set(self.outcomes(leaders)):
            if second:
                value = 0
                for subset in blocks:
                    scores = self.one(subset, subset & support, ())
                    value += max(scores[j] for j in second)
            else:
                value = sum(bool((g & -g) & support) for g in blocks)
            values[blocks] = value
        return tuple(values[g] for g in self.outcomes(leaders))

    @lru_cache(maxsize=4)
    def protections(self, seed):
        """Counterfactual Myopic deployments for all assignments under the Cold menu."""
        menu = self.menu(v7.shuffled(seed, ()))
        indices = tuple(sorted(menu))
        check(set(indices) == set(range(len(self.parts))), "missing Cold partition")
        allowed = {bit: [bit] for bit in flags(self.top)}
        groups = [self.all]
        for step in range(4):
            children = []
            for mask in groups:
                active = mask & self.top
                if active.bit_count() == 1:
                    children.append(mask)
                    continue
                scores = self.one(active, active, () if step % 2 else indices)
                peak = self.collisions(mask)["peak"][0]
                index = min(menu, key=lambda i: (-scores[i], peak[i]))
                children.extend(g for g in split(mask, self.parts[index]) if g & self.top)
            groups = children
            if step % 2:
                for group in groups:
                    winner = 1 << self.choose(group)
                    for bit in flags(group & self.top):
                        allowed[bit].append(winner)
        return {bit: tuple(row) for bit, row in allowed.items()}

    @lru_cache(maxsize=32768)
    def protected(self, leaders, step, promises):
        """Value scalar = 5 times the first checkpoint plus the second (at most 4)."""
        values = {}
        groups = self.outcomes(leaders)
        for blocks in set(groups):
            value = 0
            for subset in blocks:
                active = tuple(row for row in promises if row[0] & subset)
                if not active:
                    continue
                if step % 2:
                    first = subset & -subset
                    # Keep Myopic's deployment on each supported hypothesis
                    # unless the first survivor is that hypothesis itself.
                    if any(first not in (row[0], row[1 + step//2]) for row in active):
                        break
                    if any(row[0] == first for row in active):
                        value += 5 if step == 1 else 1
                if step < 3:
                    possible = max(self.protected(subset, step+1, active))
                    if possible < 0:
                        break
                    value += possible
            else:
                values[blocks] = value
        return tuple(values.get(g, -1) for g in groups)

    def purchase(self, seed, arm, mask, candidates, step, menus, windows, purchased, support):
        window = windows[step]
        if arm == "random":
            return self.first(mask, arm, window, purchased)
        if mask.bit_count() == 1:
            return self.fallback.first(candidates, window, purchased)
        active = mask & self.top
        check(active, "no leading wiring remains")
        if arm in ("peak", "entropy") or step >= 4 or (
                arm != "myopic" and support is not None and not (active & support)):
            return self.first(mask, "entropy" if arm == "entropy" else "peak", window, purchased)

        if arm == "targeted" and support is not None:
            promises = self.protections(seed)
            scores = self.protected(active, step, tuple(promises[t] for t in flags(active & support)))
        else:
            if arm == "myopic" or support is None:
                support = active
            second = tuple(sorted(menus[step+1])) if step % 2 == 0 else ()
            scores = self.one(active, active & support, second)
        peak = self.collisions(mask)["peak"][0]
        menu = menus[step]
        idx = min(menu, key=lambda i: (-scores[i], peak[i]))
        check(scores[idx] >= 0, "no feasible policy")
        if menu[idx] not in purchased:
            return menu[idx]
        # A repeat is constant on the current version space. Compare every
        # remaining alternative in its original seeded order.
        return min((q for q in window if q not in purchased),
                   key=lambda q: (-scores[self.index[q]], peak[self.index[q]]))


def questions(seed, panel, log, costs, seen, predictor):
    """Rebuild every controller from its own paid prefix, with no cross-arm evidence."""
    binding, shared, windows = schedule(seed, panel)
    check(_anchor_words.isdisjoint(seen), "held-out anchor")
    common = _common + replies(shared, binding, seen)
    tag = f"{seed}/{panel}"
    check(log["bindings"] == list(binding), f"{tag} device binding")
    check(len(common) == COMMON[panel] and log["common"] == common, f"{tag} common transcript")
    check(set(log["arms"]) == set(ARMS), f"{tag} arm set")
    drawing = layout(seed, panel)
    check(log["layout"] == drawing, f"{tag} public layout")
    support = (sum(predictor.wirings[key] for key in possibilities(panel, drawing))
               if drawing else None)
    initial = predictor.all
    base = list(predictor.fallback.base)
    for q, (_, y) in zip(shared, common[len(ANCHORS):], strict=True):
        initial &= predictor.votes[q][y-1]
        s, e, j = q
        base[e] &= predictor.fallback.codes[s, j][y-1]
    check(initial > 0, f"{tag} inconsistent common evidence")
    tables, charges = {}, {str(b): {} for b in BUDGETS}
    all_allowed = set(windows[-1])
    distinct = {bytes(w) for w, _ in common}
    common_ticks = sum(len(w) for w, _ in common)
    distinct_menus = {id(w): w for w in windows[:4]}
    choices = {k: predictor.menu(w) for k, w in distinct_menus.items()}
    menus = [choices[id(w)] for w in windows[:4]]
    for arm in ("myopic", "targeted", *ARMS[2:]):
        data = log["arms"][arm]
        if not drawing and arm in ("targeted", "local"):
            # The schedule specifies exactly the same choices as Myopic.
            # Share the audit only after checking all evidence for equality.
            check(data == log["arms"]["myopic"], f"{tag} changed Myopic transcript")
            for b in BUDGETS:
                charges[str(b)][arm] = charges[str(b)]["myopic"]
                tables[b, arm] = tables[b, "myopic"]
            continue
        candidates = base.copy()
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
        for tick, (q, (word, y)) in enumerate(zip(order, paid, strict=True), 1):
            first = predictor.purchase(seed, arm, mask, candidates, tick-1,
                                       menus, windows, purchased, support)
            check(q == first, f"{name}/{tick} wrong split or tie order ({q}, expected {first})")
            s, e, j = q
            candidates[e] &= predictor.fallback.codes[s, j][y-1]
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


def dense(word):
    """Count edits with a live latch, spent edits and adjacent edit pairs."""
    live = False
    active = inactive = adjacent = 0
    for i, x in enumerate(word):
        if x == 4:
            live = True
        elif x in (5, 12):
            live = False
        elif x in (6, 7):
            active += live
            inactive += not live
            adjacent += bool(i and word[i-1] in (6, 7))
            live = False
    return min(active, inactive, adjacent) >= 10


class Locked(v7.Locked):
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
            key = "unknown" if cell in ("partial", "vacancy", "occlusion", "shadow") else cell
            subset = [dict(g, cell=key) for g in groups[block]]
            pairs = dataset(subset, n, (key,), seen)
            words, traces = zip(*(xy for _, pair in pairs for xy in pair))
            if cell in PRIMARY:
                check(all(a[:-1] == b[:-1] for a, b in zip(traces[::2], traces[1::2])),
                      "premature distinguishing output")
                check(all(dense(word) for word in words), "insufficient edit interference")
            self.labels[block] = np.array([y[-1] for y in traces]).reshape(-1, 2)
            lengths = np.array(list(map(len, words)))
            check(lengths.max() <= 127 and (cell not in PRIMARY or lengths.min() >= 120),
                  "invalid history length")
            self.lengths[block] = lengths.reshape(-1, 2)
            for seq, dest, pad in ((words, self.x, b"\x0c"), (traces, self.y, b"\x00")):
                chunk = b"".join(x.ljust(127, pad) for x in seq)
                dest[:, 2*i*n:2*(i+1)*n] = np.frombuffer(chunk, np.uint8).reshape(-1, 127).T
        self.unknown = self.labels == 3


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
    loss = _upper(l, n)
    lower = 1 - _upper(l, d) if d else None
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
    tests = {key: all(gates[b]["myopic"][key] for b in FOCAL)
             for key in ("consistent", "strict")}
    passes = []
    for peer in {"myopic", "random", winner}:
        row = points["1"][peer]
        passes.append(row["targeted"]+1e-12 >= .9 and row["gain"]+1e-12 >= .1 and
                      row["ci95"][0] > 0 and all(row["by_cell"][c]+1e-12 >= -.02 for c in FAMILIAR))
    tests["promotion"] = tests["consistent"] and all(passes)
    compare(saved, tests, panel)
    return dict(winner=winner, myopic={b: gates[b]["myopic"] for b in FOCAL}, **tests)


def registration(run):
    receipt = read(run / "receipt.json")
    files = {p.relative_to(run).as_posix(): digest(p) for p in run.rglob("*")
             if p.is_file() and p != run / "receipt.json" and not p.name.endswith(".tmp")}
    check(files == receipt["sha256"], "modified, missing or extra artifacts")
    start, freeze = read(run / "start.json"), read(ROOT / "configs/freeze-v8.json")
    cfg = start["config"]
    check(start["mode"] == "locked" and cfg["version"] == 8 and
          cfg == read(ROOT / "configs/apex-v8.json"), "not a registered v8 run")
    check(freeze["time"] <= start["started"] and freeze["files"] == start["files"],
          "registration mismatch")
    required = {"configs/apex-v8.json", "PROTOCOL-v8.md", "docs/v8-cohort.md",
                "apex/campaign.py", "apex/replay.py", "apex/stats.py", "apex/cohort.py",
                "prism/replay.py", "tools/verify_v2.py"}
    check(required <= set(freeze["files"]), "incomplete source registration")
    for path, expected in freeze["files"].items():
        check(digest(ROOT / path) == expected, f"modified source {path}")
    saved, acquisition = read(run / "selection.json"), read(run / "acquisition.json")
    check(acquisition["selection"] == files["selection.json"] and
          saved["time"] <= acquisition["time"], "unbound validation choice")
    ids = set(map(str, cfg["seeds"]))
    check(cfg["seeds"] == list(range(60001, 62561)) and cfg["locked"]["n"] == 6144 and
          tuple(cfg["budgets"]) == BUDGETS and tuple(map(str, cfg["focal"])) == FOCAL and
          cfg["validation"]["n"] == 1024 and cfg["bootstrap"] == 2000 and
          cfg["bootstrap_seed"] == 81012257 and
          cfg["gate"] == dict(gain=.1, absolute=.9, loss=.02, bytes=512) and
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


def exact_change(registry, group, tag, protected=True):
    """Require exact recovery for changes on all supported devices."""
    target = group["targeted"]
    if target == group["myopic"]:
        return "unchanged"
    if not registry.exact[target]:
        check(not protected, f"{tag} changed Myopic without exact recovery")
        return "lost_exact" if registry.exact[group["myopic"]] else "both_wrong"
    return "both_exact" if registry.exact[group["myopic"]] else "repaired"


def slots(run, seeds, ids, registry, saved, validation, seen):
    ordered = list(map(str, seeds))
    check(set(ids) == set(PANELS) and all(set(index) == set(ordered) for index in ids.values()),
          "incomplete table index")
    predictor = Predictor()
    checks = {p: {b: dict(unchanged=0, repaired=0, both_exact=0, lost_exact=0, both_wrong=0)
                  for b in FOCAL} for p in PANELS}
    stress_matches = 0
    held, cache = {p: [] for p in PANELS}, {}
    for seed, s in zip(seeds, ordered):
        folder = run / s
        log, costs = read(folder / "labels.json.gz"), read(folder / "costs.json")
        check(set(log) == set(costs) == set(PANELS), f"{s} panel set")
        raw = (folder / "models.bin").read_bytes()
        pos = 0
        for panel, arms in PANELS.items():
            tables = questions(seed, panel, log[panel], costs[panel], seen, predictor)
            supported = (panel != "stress" or tuple(log[panel]["bindings"]) in
                         possibilities("stress", log[panel]["layout"]))
            if panel == "stress" and supported:
                stress_matches += 1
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
                    outcome = exact_change(registry, group, f"{s}/{panel}/{b}", supported)
                    checks[panel][str(b)][outcome] += 1
            check(val == saved[panel]["seeds"][s], f"{s}/{panel} validation replay mismatch")
            held[panel].append(val)
        check(pos == len(raw), f"{s} trailing controller bytes")
    check(registry.used == len(registry.tables), "unreferenced table")
    winners = {p: selection(saved[p], held[p], arms[1:]) for p, arms in PANELS.items()}
    return winners, checks, stress_matches


def audit(run):
    cfg, saved, files = registration(run)
    check(product(decode((run / "reference.cpt").read_bytes())) == (18, []), "reference mismatch")
    seen = set()
    dataset(read(run / "development.json.gz"), cfg["development"]["n"], FAMILIAR, seen)
    validation = Panel(read(run / "validation.json.gz"), cfg["validation"]["n"], FAMILIAR, seen)
    locked = Locked(read(run / "locked.json.gz"), cfg["locked"]["n"], seen)
    ids = read(run / "ids.json")
    registry = Registry((run / "tables.bin").read_bytes(), read(run / "products.json"))
    winners, checks, stress_matches = slots(run, cfg["seeds"], ids, registry, saved, validation, seen)
    del saved, validation, seen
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
                entropy_splits_checked=True, myopic_splits_checked=True,
                local_splits_checked=True, targeted_splits_checked=True,
                singleton_fallback_checked=True, focal_changes=checks,
                stress_in_contract=stress_matches,
                replicated=all(panels[p]["consistent"] for p in ("ring", "tile")),
                universal=all(p["consistent"] for p in panels.values()),
                intervals_recomputed=False, binomial_bounds_recomputed=True,
                locked_source="independent stepwise replay including tick accuracy")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v8")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.run), indent=2))
    except (ValueError, TypeError, KeyError, IndexError, OSError, EOFError) as error:
        parser.exit(1, f"v8 audit failed: {error}\n")
