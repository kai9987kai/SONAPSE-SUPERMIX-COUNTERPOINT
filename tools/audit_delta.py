"""Read-only V9 audit of every purchase, deployment and held-out history."""
import argparse
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import audit_apex as v8
from tools.audit_apex import flags, replies, split
from tools.audit_focus import Panel
from tools.audit_frontier import ANCHORS, WORDS
from tools.audit_horizon import BUDGETS, FOCAL, WIDTH, Registry, upper95
from tools.audit_pinpoint import compare, digest
from tools.audit_v2 import FAMILIAR, check, dataset, read, selection, truth
from tools.verify_v2 import decode, product


ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ("curtain", "hinge", "fuse", "phantom")
CELLS = v8.CELLS + PRIMARY
MISSING = ("partial", "vacancy", "occlusion", "shadow", "phantom")
ARMS = ("targeted", "local", "myopic", "peak", "entropy", "random")
DRAWINGS = {"pulse": "tile", "blackout": "tile", "duplex": "paired", "rotary": "ring"}
STRUCTURED = tuple(DRAWINGS) + v8.STRUCTURED
COMMON = {**dict.fromkeys(DRAWINGS, 72), **v8.COMMON}
PANELS = dict.fromkeys(COMMON, ARMS)
_upper = lru_cache(maxsize=512)(upper95)


def layout(seed, panel):
    return v8.layout(seed, DRAWINGS.get(panel, panel))


def possibilities(panel, order):
    return v8.possibilities(DRAWINGS.get(panel, panel), order)


def schedule(seed, panel):
    binding, shared, windows = v8.schedule(seed, DRAWINGS.get(panel, panel))
    if panel == "blackout":
        windows[2] = windows[3] = tuple(q for q in windows[0] if q[2] < 2)
    elif panel in DRAWINGS:
        windows[1] = windows[3] = tuple(q for q in windows[0] if q[0] >= 9 and q[2] == 2)
    return binding, shared, windows


class Predictor(v8.Predictor):
    """Independent four-question plan over the leaders of the V8 predictor."""
    def __init__(self):
        super().__init__()
        self.keys = {bit: key for key, bit in self.wirings.items()}

    @lru_cache(maxsize=1024)
    def rank(self, device, prediction):
        if device == prediction:
            return 3
        # Compare the sockets assigned to ARM and SWAP on the two devices.
        true, proposed = self.keys[device], self.keys[prediction]
        if true.index(4) != proposed.index(4):
            return 0
        return 2 if true.index(6) == proposed.index(6) else 1

    def credit(self, device, local, proposed, checkpoint):
        """Base 5 encodes three priorities. Each count is at most four."""
        changed = local != proposed
        if changed and self.rank(device, proposed) <= self.rank(device, local):
            return -1
        if checkpoint == 1:
            return 25 * changed
        return 5 * (proposed == device) + changed

    @lru_cache(maxsize=65536)
    def plan(self, leaders, promises, future):
        """Score each allowed first split and its best feasible continuation."""
        values = {}
        groups = self.outcomes(leaders)
        checkpoint = {3: 1, 1: 2}.get(len(future))
        for blocks in {groups[i] for i in future[0]}:
            total = 0
            for subset in blocks:
                active = tuple(row for row in promises if row[0] & subset)
                if not active:
                    continue
                if checkpoint:
                    winner = subset & -subset
                    credits = [self.credit(row[0], row[checkpoint], winner, checkpoint)
                               for row in active]
                    if min(credits) < 0:
                        break
                    total += sum(credits)
                if len(future) > 1:
                    best = max(self.plan(subset, active, future[1:]))
                    if best < 0:
                        break
                    total += best
            else:
                values[blocks] = total
        return tuple(values.get(g, -1) for g in groups)

    def purchase(self, seed, arm, mask, candidates, step, menus, windows, purchased,
                 support, promises=None):
        if (arm != "targeted" or support is None or mask.bit_count() == 1 or
                step >= 4 or not (mask & support)):
            return super().purchase(seed, arm, mask, candidates, step, menus, windows,
                                    purchased, support)
        rows = tuple(promises[t] for t in flags(mask & support))
        future = tuple(tuple(sorted(m)) for m in menus[step:])
        scores = self.plan(mask & self.top, rows, future)
        peak = self.collisions(mask)["peak"][0]

        def key(i):
            return -scores[i], peak[i]

        index = min(menus[step], key=key)
        check(scores[index] >= 0, "no feasible plan")
        winner = menus[step][index]
        if winner in purchased:
            winner = min((q for q in windows[step] if q not in purchased),
                         key=lambda q: key(self.index[q]))
            check(scores[self.index[winner]] >= 0, "infeasible repeated split")
        return winner

    def deployments(self, seed, support, menus, windows, local=None):
        """Visit all four supported devices without reading any actual transcript."""
        arm = "local" if local is None else "targeted"
        rows = {bit: [bit] for bit in flags(support)}
        check(len(rows) == 4, "wrong number of mounting hypotheses")
        front = [(self.all, set())]
        for step in range(4):
            following = []
            for mask, paid in front:
                # The only remaining program is invariant to every later answer.
                if mask.bit_count() == 1:
                    following.append((mask, paid))
                    continue
                q = self.purchase(seed, arm, mask, None, step, menus, windows, paid,
                                  support, local)
                for group in split(mask, self.votes[q]):
                    if group & support:
                        following.append((group, paid | {q}))
            front = following
            if step % 2:
                for group, _ in front:
                    winner = 1 << self.choose(group)
                    for device in flags(group & support):
                        rows[device].append(winner)
        check(all(len(row) == 3 for row in rows.values()), "incomplete mounting coverage")
        if local is not None:
            credits = [self.credit(t, local[t][b], rows[t][b], b) for t in rows for b in (1, 2)]
            check(min(credits) >= 0, "unsupported change to Local on a planned branch")
            future = tuple(tuple(sorted(m)) for m in menus)
            check(sum(credits) == max(self.plan(self.top, tuple(local.values()), future)),
                  "deployed branches disagree with optimal plan")
        return {t: tuple(row) for t, row in rows.items()}


def questions(seed, panel, log, costs, seen, predictor, ranks=None):
    """Rebuild every controller from its own paid prefix, with no cross-arm evidence."""
    binding, shared, windows = schedule(seed, panel)
    check(v8._anchor_words.isdisjoint(seen), "held-out anchor")
    common = v8._common + replies(shared, binding, seen)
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
    plans, actual = {}, predictor.wirings[binding]
    if drawing:
        plans["local"] = predictor.deployments(seed, support, menus, windows)
        plans["targeted"] = predictor.deployments(seed, support, menus, windows, plans["local"])
    for arm in ("myopic", "targeted", "local", *ARMS[3:]):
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
                                       menus, windows, purchased, support, plans.get("local"))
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
                winner = predictor.choose(mask)
                if b <= 2 and arm in plans and actual & support:
                    check(plans[arm][actual][b] == 1 << winner,
                          f"{name}/{b} planned and paid controllers disagree")
                if b <= 2 and arm in plans and ranks is not None:
                    ranks[b, arm] = predictor.rank(actual, 1 << winner)
                tables[b, arm] = predictor.table(winner, binding)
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
    return min(active, inactive, adjacent) >= 12


def safe_events(cell, slot):
    if cell == "curtain":
        return (8, 11, 10-slot)
    if cell == "phantom":
        return (8, 11)
    if cell == "fuse":
        return (8, 10-slot, 2-2*slot, 3-2*slot)
    return (8, 9, 10, 11)


def inspect_pairs(cell, groups, pairs):
    """Check the four edit schedules, one-cue contrasts and 32-pair orientation blocks."""
    first_answers = []
    for i, (g, (_, ((x, a), (y, b)))) in enumerate(zip(groups, pairs, strict=True)):
        delay = (8, 16, 32, 64)[i % 4]
        mode, interrupted = i // 4 % 4, i // 16 % 2
        pattern = ((7,), (6,), (6, 6, 7, 7), (7, 6))[mode]
        check(g["delay"] == delay, "wrong delay schedule")
        check(120 <= len(x) <= 127, "invalid history length")
        check(a[:-1] == b[:-1], "premature distinguishing output")
        check(dense(x) and dense(y), "insufficient edit interference")
        first_answers.append(a[-1])
        if cell == "phantom":
            check(min(a[-1], b[-1]) == 1 + ((i ^ mode) & 1), "wrong Phantom answer")
        side = int(a[-1] == 3) if cell == "phantom" else a[-1] - 1
        direction = side ^ ((i % 32).bit_count() % 2)
        if not i % 32:
            orientation = direction
        check(direction == orientation, "orientation changed within block")

        # Decode stages by walking the observed symbols, independently of the
        # generator. Leading query/idle padding must leave no room for one more.
        end = len(x) - delay - 1
        cue = next(j for j in range(end) if x[j] != y[j])
        pos = 0
        while pos < end and x[pos] in (8, 9, 10, 11):
            pos += 1
        check(x[0] in (9, 10, 11), "missing initial query")
        early = cell in ("curtain", "phantom")
        if early:
            check(cue == pos and x[cue] ^ y[cue] == (2 if cell == "phantom" else 1)
                  and max(x[cue], y[cue]) < (4 if cell == "phantom" else 2), "bad early cue")
            pos += 1
            end -= 2
        else:
            check(x[pos] < 2 and x[pos+1] in (2, 3), "missing initial operands")
            pos += 2
            if cell == "hinge":
                end -= 5
        stages = 0
        cancellations = []
        middle = None
        carrier = 0
        while pos < end:
            if cell == "fuse" and pos + 1 == cue:
                check(x[pos] == 4 and {x[cue], y[cue]} == {pattern[0], 4} and
                      x[pos+2] == 2 - truth(x[:pos] + bytes([10]))[-1] and
                      x[pos+3] == pattern[0] and x[pos+4] in (2, 3), "bad Fuse cue")
                middle, carrier = stages, 0
                pos += 5
            op = pattern[stages % len(pattern)]
            if x[pos:pos+2] == bytes([4, 5]):
                check(x[pos+2:pos+6] == bytes([op, 4, op, op]), "invalid interruption")
                cancellations.append(stages // 4)
                pos += 6
            else:
                u, v, w, z = x[pos:pos+4]
                context = cell if early or middle is not None else None
                before = safe_events(context, carrier)
                after = safe_events(context, carrier ^ int(op == 6))
                check(((v, w, z) == (4, op, op) and u in (*before, op)) or
                      ((u, w, z) == (4, op, op) and v in (*before, 4)) or
                      ((u, v, w) == (4, op, op) and z in (*after, op)), "wrong edit schedule")
                pos += 4
            carrier ^= int(op == 6)
            stages += 1
        check(pos == end and stages >= 12, "wrong stage count")
        check(cancellations == list(range(interrupted * (stages // 4))),
              "wrong interruption schedule")
        fixed = 4 if early else 8
        more = 4*(stages+1) + 2*interrupted*((stages+1)//4)
        check(fixed + more + delay + 1 > len(x), "unused room for an edit stage")
        if cell == "fuse":
            check(middle == stages // 2, "misplaced Fuse cue")
        elif cell == "hinge":
            check(cue == end+2 and x[end] == 4 - truth(x[:end] + bytes([9]))[-1] and
                  x[end+1] == (4 if interrupted else 8) and
                  {x[cue], y[cue]} == {8, 4+interrupted} and
                  x[end+3] == pattern[0] and x[end+4] in (2, 3), "bad Hinge cue")
            carrier = 0
        else:
            if cell == "phantom":
                carrier = 0
            check(x[end] // 2 == 1-carrier and x[end+1] == 10-carrier, "invalid decoy")
        parity = (i // 2 ^ i // 32) & 1
        check(x[-1] == (11 if parity else 9 + carrier), "wrong terminal query")
    n = len(first_answers)
    expected = [n//4, n//4, n//2] if cell == "phantom" else [n//2, n//2, 0]
    check([first_answers.count(y) for y in (1, 2, 3)] == expected, "unbalanced first answers")


class Locked(v8.Locked):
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
            key = "unknown" if cell in MISSING else cell
            subset = [dict(g, cell=key) for g in groups[block]]
            pairs = dataset(subset, n, (key,), seen)
            words, traces = zip(*(xy for _, pair in pairs for xy in pair))
            if cell in v8.PRIMARY:
                check(all(v8.dense(w) for w in words), "insufficient V8 edit interference")
                check(all(a[:-1] == b[:-1] for a, b in zip(traces[::2], traces[1::2])),
                      "premature distinguishing output")
            if cell in PRIMARY:
                inspect_pairs(cell, groups[block], pairs)
            self.labels[block] = np.array([y[-1] for y in traces]).reshape(-1, 2)
            lengths = np.array(list(map(len, words)))
            check(lengths.max() <= 127 and (cell not in v8.PRIMARY + PRIMARY or lengths.min() >= 120),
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


class Intervals:
    """Replay the registered bootstrap independently from the verified pair bits.

    Reuse identical random streams across comparisons. Drawing weights are
    generated in seed order. Histories can share one representative only if
    all paired differences agree under this particular contrast.
    """
    def __init__(self, bits, n, seeds, draws, seed):
        self.n, self.seeds, self.draws = n, seeds, draws
        stream, *self.streams = np.random.SeedSequence(seed).spawn(1 + len(PRIMARY))
        rng = np.random.default_rng(stream)
        self.weights = rng.multinomial(seeds, np.full(seeds, 1/seeds), size=draws).astype(np.int32)
        scores = np.unpackbits(bits, axis=1, count=n*len(PRIMARY)).astype(np.int8)
        self.totals = scores.sum(axis=1)
        self.cells = np.ascontiguousarray(scores.T).reshape(len(PRIMARY), n, -1)
        self.dense = {}

    def sample(self, family, target, baseline):
        """Preserve first occurrence when compressing identical paired outcomes."""
        rows = self.cells[family]
        delta = rows[:, target] - rows[:, baseline]
        groups = {}
        for i, row in enumerate(delta):
            group = groups.setdefault(row.tobytes(), [i, 0])
            group[1] += 1
            if len(groups)*16 > self.n:
                if family not in self.dense:
                    self.dense[family] = self.draw_rows(family)
                return self.dense[family]
        first, size = zip(*groups.values())
        return self.draw_rows(family, first, size)

    @lru_cache(maxsize=16)
    def draw_rows(self, family, first=None, size=None):
        """Count clean pairs for every table, before taking paired differences."""
        rng = np.random.default_rng(self.streams[family])
        rows = self.cells[family]
        result = np.empty((self.draws, rows.shape[1]), np.int32)
        if size is not None:
            probabilities = np.asarray(size) / self.n
            rows = rows[list(first)]
        for start in range(0, self.draws, 256):
            block = result[start:start+256]
            if size is None:
                picks = rng.integers(self.n, size=(len(block), self.n))
                counts = np.array([np.bincount(draw, minlength=self.n) for draw in picks])
            else:
                counts = rng.multinomial(self.n, probabilities, size=len(block))
            np.einsum("ij,jk->ik", counts.astype(np.int32), rows, out=block)
        return result

    def bounds(self, pair_ids):
        check(len(pair_ids) == self.seeds, "wrong number of bootstrap seeds")
        target, baseline = np.asarray(pair_ids).T
        if np.array_equal(target, baseline):
            return {k: [0., 0.] for k in ("ci95", "seed95", "crossed95")}
        left, right = np.unique(np.asarray(pair_ids), axis=0).T
        totals = sum(self.sample(j, left, right) for j in range(len(PRIMARY)))
        gaps = totals[:, target] - totals[:, baseline]
        actual = self.totals[target] - self.totals[baseline]
        sums = (gaps.sum(axis=1), self.weights @ actual,
                np.einsum("ij,ij->i", self.weights, gaps, dtype=np.int64))
        trials = np.asarray(sums) / (len(PRIMARY)*self.n*self.seeds)
        limits = np.percentile(trials, (2.5, 97.5), axis=1).T.tolist()
        return dict(zip(("ci95", "seed95", "crossed95"), limits))


def split_rows(run, name):
    """Check the length-prefixed history digest separately from the gzip bytes."""
    groups = read(run / (name + ".json.gz"))
    result = read(run / (name + "-audit.json"))
    digest_rows = sha256()
    ticks = 0
    for group in groups:
        for word in group["words"]:
            ticks += len(word)
            digest_rows.update(bytes([len(word)]) + bytes(word))
    check(result["groups"] == len(groups) and result["episodes"] == 2*len(groups) and
          result["ticks"] == ticks and result["sha256"] == digest_rows.hexdigest(),
          f"{name} history digest or totals mismatch")
    return groups


def disjoint_archives(seen):
    """Compare full V9 histories to each previously sealed split one at a time."""
    checked = 0
    for version in range(2, 9):
        root = ROOT / "runs" / f"v{version}"
        receipt = read(root / "receipt.json")["sha256"]
        for split_name in ("development", "validation", "locked"):
            path = root / (split_name + ".json.gz")
            check(receipt[path.name] == digest(path), f"unbound earlier split {path}")
            groups = read(path)
            check(seen.isdisjoint(bytes(w) for g in groups for w in g["words"]),
                  f"V9 history reused from {path}")
            checked += 2*len(groups)
            del groups
    return checked


def decision(panel, ids, ordered, winner, counts, bits, exact, n, report, saved, intervals):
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
            result.update(intervals.bounds(pair_ids))
            compare(doc, result, label)
            points[b][peer], gates[b][peer] = result, gate(result)
            compare(saved["gates"][b][peer], gates[b][peer], label)
    tests = {key: all(gates[b]["local"][key] for b in FOCAL)
             for key in ("consistent", "strict")}
    passes = []
    for peer in {"local", "random", winner}:
        row = points["1"][peer]
        passes.append(row["targeted"]+1e-12 >= .9 and row["gain"]+1e-12 >= .1 and
                      row["ci95"][0] > 0 and all(row["by_cell"][c]+1e-12 >= -.02 for c in FAMILIAR))
    tests["promotion"] = tests["consistent"] and all(passes)
    compare(saved, tests, panel)
    return dict(winner=winner, local={b: gates[b]["local"] for b in FOCAL}, **tests)


def registration(run):
    receipt = read(run / "receipt.json")
    files = {p.relative_to(run).as_posix(): digest(p) for p in run.rglob("*")
             if p.is_file() and p != run / "receipt.json" and not p.name.endswith(".tmp")}
    check(files == receipt["sha256"], "modified, missing or extra artifacts")
    start, freeze = read(run / "start.json"), read(ROOT / "configs/freeze-v9.json")
    cfg = start["config"]
    check(start["mode"] == "locked" and cfg["version"] == 9 and
          cfg == read(ROOT / "configs/delta-v9.json"), "not a registered v9 run")
    check(freeze["time"] <= start["started"] and freeze["files"] == start["files"],
          "registration mismatch")
    required = {"configs/delta-v9.json", "PROTOCOL-v9.md", "docs/v9-cohort.md",
                "delta/campaign.py", "delta/replay.py", "delta/stats.py", "delta/cohort.py",
                "apex/replay.py", "prism/replay.py", "tools/verify_v2.py"}
    required.update(f"runs/v{i}/receipt.json" for i in range(2, 9))
    check(required <= set(freeze["files"]), "incomplete source registration")
    for path, expected in freeze["files"].items():
        check(digest(ROOT / path) == expected, f"modified source {path}")
    saved, acquisition = read(run / "selection.json"), read(run / "acquisition.json")
    check(acquisition["selection"] == files["selection.json"] and
          saved["time"] <= acquisition["time"] <= receipt["finished"], "unbound validation choice")
    ids = set(map(str, cfg["seeds"]))
    check(cfg["seeds"] == list(range(70001, 73073)) and cfg["locked"]["n"] == 7168 and
          tuple(cfg["budgets"]) == BUDGETS and tuple(map(str, cfg["focal"])) == FOCAL and
          cfg["dev_seeds"] == list(range(9001, 9193)) and
          cfg["development"]["n"] == 192 and cfg["validation"]["n"] == 1024 and
          cfg["bootstrap"] == 2000 and cfg["bootstrap_seed"] == 90615717 and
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
    """Check the no-loss property separately from the rank and plan checks."""
    target = group["targeted"]
    if target == group["local"]:
        return "unchanged"
    if not registry.exact[target]:
        check(not protected or not registry.exact[group["local"]], f"{tag} lost exact Local")
        return "lost_exact" if registry.exact[group["local"]] else "both_wrong"
    return "both_exact" if registry.exact[group["local"]] else "repaired"


def slots(run, seeds, ids, registry, saved, validation, seen):
    ordered = list(map(str, seeds))
    check(set(ids) == set(PANELS) and all(set(index) == set(ordered) for index in ids.values()),
          "incomplete table index")
    predictor = Predictor()
    checks = {p: {b: dict(unchanged=0, repaired=0, both_exact=0, lost_exact=0, both_wrong=0)
                  for b in FOCAL} for p in PANELS}
    transitions = {p: {b: {} for b in FOCAL} for p in STRUCTURED}
    stress_matches = 0
    held, cache = {p: [] for p in PANELS}, {}
    for seed, s in zip(seeds, ordered):
        folder = run / s
        log, costs = read(folder / "labels.json.gz"), read(folder / "costs.json")
        check(set(log) == set(costs) == set(PANELS), f"{s} panel set")
        raw = (folder / "models.bin").read_bytes()
        pos = 0
        for panel, arms in PANELS.items():
            ranks = {}
            tables = questions(seed, panel, log[panel], costs[panel], seen, predictor, ranks)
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
                    if panel in STRUCTURED:
                        a, z = ranks[b, "local"], ranks[b, "targeted"]
                        check(all((ranks[b, arm] == 3) == registry.exact[group[arm]]
                                  for arm in ("local", "targeted")), "rank and product disagree")
                        check(not supported or outcome == "unchanged" or z > a,
                              f"{s}/{panel}/{b} rank did not improve")
                        tally = transitions[panel][str(b)]
                        key = f"{a}->{z}"
                        tally[key] = tally.get(key, 0) + 1
            check(val == saved[panel]["seeds"][s], f"{s}/{panel} validation replay mismatch")
            held[panel].append(val)
        check(pos == len(raw), f"{s} trailing controller bytes")
    check(registry.used == len(registry.tables), "unreferenced table")
    winners = {p: selection(saved[p], held[p], arms[1:]) for p, arms in PANELS.items()}
    return winners, checks, transitions, stress_matches


def audit(run):
    cfg, saved, files = registration(run)
    check(product(decode((run / "reference.cpt").read_bytes())) == (18, []), "reference mismatch")
    seen = set()
    dataset(split_rows(run, "development"), cfg["development"]["n"], FAMILIAR, seen)
    validation = Panel(split_rows(run, "validation"), cfg["validation"]["n"], FAMILIAR, seen)
    locked = Locked(split_rows(run, "locked"), cfg["locked"]["n"], seen)
    prior_episodes = disjoint_archives(seen)
    ids = read(run / "ids.json")
    registry = Registry((run / "tables.bin").read_bytes(), read(run / "products.json"))
    winners, checks, transitions, stress_matches = slots(
        run, cfg["seeds"], ids, registry, saved, validation, seen)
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
    intervals = Intervals(bits, locked.n, len(ordered), cfg["bootstrap"], cfg["bootstrap_seed"])
    panels = {p: decision(p, ids[p], ordered, winners[p], counts, bits, registry.exact,
                          locked.n, report[p], verdict[p], intervals) for p in PANELS}
    per_seed = sum(map(len, PANELS.values()))
    return dict(files=files, seeds=len(ordered), distinct=registry.used,
                model_slots=len(ordered)*len(BUDGETS)*per_seed, locked_groups=len(locked.labels),
                validation_replays=len(ordered)*(per_seed-len(PANELS)), panels=panels,
                common_predictor_recomputed=True, random_splits_checked=True,
                peak_splits_checked=True, entropy_splits_checked=True, myopic_splits_checked=True,
                local_splits_checked=True, targeted_splits_checked=True,
                singleton_fallback_checked=True, focal_changes=checks,
                stress_in_contract=stress_matches, rank_transitions=transitions,
                planned_devices=len(ordered)*len(STRUCTURED)*4, planned_rank_checks=True,
                purchases=len(ordered)*per_seed*2*max(BUDGETS),
                replicated=all(panels[p]["consistent"] for p in ("pulse", "blackout")),
                universal=all(p["consistent"] for p in panels.values()),
                prior_histories_checked=prior_episodes,
                intervals_recomputed=True, binomial_bounds_recomputed=True,
                locked_source="independent stepwise replay including tick accuracy")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v9")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.run), indent=2))
    except (ValueError, TypeError, KeyError, IndexError, OSError, EOFError) as error:
        parser.exit(1, f"v9 audit failed: {error}\n")
