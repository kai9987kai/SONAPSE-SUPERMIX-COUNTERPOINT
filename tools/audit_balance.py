"""Read-only V10 verification using the independent V9 predictor and task checker."""
import argparse
from functools import lru_cache
import gzip
from hashlib import sha256
from itertools import product as combine
import json
from pathlib import Path
import sys

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import audit_apex as v8, audit_delta as v9
from tools.audit_apex import flags, replies, split
from tools.audit_delta import (COMMON, STRUCTURED, Intervals, layout, possibilities, schedule,
                               split_rows, exact_change)
from tools.audit_focus import Panel
from tools.audit_frontier import ANCHORS, WORDS
from tools.audit_horizon import BUDGETS, FOCAL, WIDTH, Registry, upper95
from tools.audit_pinpoint import compare, digest
from tools.audit_v2 import FAMILIAR, check, dataset, read, selection, truth
from tools.verify_v2 import decode, product


ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ("parcel", "switch", "overwrite", "blank")
CELLS = v9.CELLS + PRIMARY
MISSING = v9.MISSING + ("blank",)
ARMS = v9.ARMS + ("guarded",)
PANELS = dict.fromkeys(COMMON, ARMS)
_upper = lru_cache(maxsize=512)(upper95)


def practice_bank(predictor):
    """Read only unlabelled bytes. Independently run the 24 canonical controllers."""
    raw = gzip.decompress((ROOT/"data/v10-practice.bin.gz").read_bytes())
    fingerprint = sha256(raw).hexdigest()
    check(fingerprint=="df685c4092127d5d37f6a902a5374ec4eb74835539e7349aec0144a6e170a3a4",
          "changed rehearsal inputs")
    words = []
    cursor = 0
    while cursor<len(raw):
        n = raw[cursor]
        word = raw[cursor+1:cursor+1+n]
        check(n==len(word) and word[0]==12 and max(word)<=12,"invalid rehearsal")
        words.append(word)
        cursor += n+1
    check(len(words)==len(set(words))==32768,"incomplete rehearsal")
    for x,y in zip(words[::2],words[1::2],strict=True):
        check(sum(a!=b for a,b in zip(x,y,strict=True))==1,"invalid practice contrast")
    length = max(map(len,words))
    data = b"".join(w.ljust(length,b"\x0c") for w in words)
    events = np.frombuffer(data,np.uint8).reshape(len(words),length).T.copy()

    def roll(program):
        matrix = np.asarray(decode(program),dtype=np.int32)
        states = np.zeros(len(words),dtype=np.int32)
        out = np.empty_like(events)
        for i,inputs in enumerate(events):
            states,out[i] = matrix[states,inputs].T
        return out

    identity = tuple(range(9))
    target = roll(predictor.table(predictor.wirings[identity].bit_length()-1,identity))
    labels = target[np.array(list(map(len,words)))-1,np.arange(len(words))]
    check((labels[::2]!=labels[1::2]).all(),"uncontrasted rehearsal")
    counts,archived = {},{}
    for key,bit in predictor.wirings.items():
        program = predictor.table(bit.bit_length()-1,identity)
        hits = (roll(program)==target).all(axis=0).reshape(4,4096,2).all(2)
        label = ",".join(str(key[e]) for e in v8.KEYS)
        archived[label] = counts[program] = hits.sum(axis=1).tolist()
    # Derive each relative permutation by compiling and comparing the bytes.
    matches = {(t,d):counts[predictor.table(d.bit_length()-1,binding)]
               for binding,t in predictor.wirings.items() for d in flags(predictor.top)}
    return matches,set(words),dict(sha256=fingerprint,banks=["value","guard","write","location"],
                                   pairs=16384,distinct=32768,agreements=archived)


class Predictor(v9.Predictor):
    def __init__(self):
        super().__init__()
        self.profile,self.words,self.receipt = practice_bank(self)

    @lru_cache(65536)
    def possible_maps(self,leaders,base,slots):
        """Map each reachable pair of checkpoints to a bit set of legal first tests.

        Filter exact losses and second-checkpoint regressions at leaves. This
        builds a complete inverse index independently of the live plan search.
        """
        by_split,paths = {},{}
        available = self.outcomes(leaders)
        for test in slots[0]:
            part = available[test]
            by_split[part] = by_split.get(part,0) | (1<<test)
        for split_masks,tests in by_split.items():
            children = []
            for mask in split_masks:
                active = tuple(z for z in base if z[0] & mask)
                if not active:
                    continue
                d = mask & -mask
                if len(slots)==1:
                    if any((d!=t and y==t) or (d!=y and
                           sum(self.profile[t,d])-sum(self.profile[t,y])<=256)
                           for t,x,y in active):
                        break
                    block = [tuple((t,0,d) for t,_,_ in active)]
                else:
                    block = self.possible_maps(mask,active,slots[1:])
                    if len(slots)==3:
                        if any(t==x and d!=x for t,x,_ in active):
                            break
                        block = [tuple((t,d,y) for t,_,y in leaf) for leaf in block]
                if not block:
                    break
                children.append(block)
            else:
                for branch in combine(*children):
                    path = tuple(sorted(sum(branch,())))
                    paths[path] = paths.get(path,0) | tests
        return paths

    @lru_cache(8192)
    def optimum(self,base,slots):
        reachable = self.possible_maps(self.top,base,slots)
        check(base in reachable,"Local outcome unreachable")
        def cost(path):
            diff = [[a-b for a,b in zip(self.profile[t,d],self.profile[t,x],strict=True)]
                    for (t,d,_),(_,x,_) in zip(path,base,strict=True)]
            net = sum(map(sum,diff))
            if net<0 or sum(sum(r)>0 for r in diff)<2*sum(sum(r)<0 for r in diff):
                return (1,)
            worst = min(map(sum,zip(*diff)))
            changed = sum((a!=x)+(b!=y) for (_,a,b),(_,x,y) in zip(path,base,strict=True))
            late = sum(sum(self.profile[t,b]) for t,_,b in path)
            return (0,-net-4*worst,-net,sum(t!=b for t,_,b in path),-late,changed,path)
        return min(reachable,key=cost)

    def purchase(self,seed,arm,mask,candidates,step,menus,windows,purchased,support,promises=None):
        if arm!="balanced":
            return super().purchase(seed,arm,mask,candidates,step,menus,windows,
                                    purchased,support,promises)
        if support is None or mask.bit_count()==1 or step>=4 or not (mask & support):
            return v8.Predictor.purchase(self,seed,"local",mask,candidates,step,menus,
                                         windows,purchased,support)
        local = tuple(promises.values())
        slots = tuple(tuple(sorted(m)) for m in menus)
        goal = self.optimum(local,slots)
        subset = tuple(row for row in local if row[0] & mask)
        desired = tuple((t,x if step<2 else 0,y) for t,x,y in goal if t & mask)
        allowed = self.possible_maps(self.top & mask,subset,slots[step:])[desired]
        peak = self.collisions(mask)["peak"][0]
        available = (i for i in menus[step] if allowed & (1<<i))
        chosen = menus[step][min(available,key=lambda i:peak[i])]
        if chosen not in purchased:
            return chosen
        return min((q for q in windows[step] if q not in purchased and allowed & (1<<self.index[q])),
                   key=lambda q:peak[self.index[q]])

    def balanced(self,seed,support,menus,windows,local):
        """Follow real legal questions on all four hypothetical branches."""
        slots = tuple(tuple(sorted(m)) for m in menus)
        plan = {z[0]:z for z in self.optimum(tuple(local.values()),slots)}
        active = [(self.all,set())]
        for k in range(4):
            layer = []
            for mask,used in active:
                if mask.bit_count()==1:
                    layer.append((mask,used))
                else:
                    q = self.purchase(seed,"balanced",mask,None,k,menus,windows,used,support,local)
                    check(q not in used and q in windows[k],"impossible planned question")
                    for group in split(mask,self.votes[q]):
                        if group & support:
                            layer.append((group,used|{q}))
            active = layer
            if k%2:
                for group,_ in active:
                    for t in flags(group & support):
                        deployed = 1 << self.choose(group)
                        check(deployed==plan[t][k//2+1],"unrealized joint map")
                        check(local[t][k//2+1]!=t or deployed==t,"lost exact recovery")
                        if k==1:
                            check((local[t][1]==t)==(deployed==t),"wrong one-replay ceiling")
        return plan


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
        plans["guarded"] = predictor.deployments(seed, support, menus, windows, plans["local"])
        plans["targeted"] = predictor.balanced(seed, support, menus, windows, plans["local"])
    for arm in ("myopic", "targeted", "local", *ARMS[3:]):
        data = log["arms"][arm]
        if not drawing and arm in ("targeted", "local", "guarded"):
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
            buyer = {"targeted":"balanced","guarded":"targeted"}.get(arm,arm)
            first = predictor.purchase(seed, buyer, mask, candidates, tick-1,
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



def other_member(word,cell,index,delay):
    """Recover the unshown twin of a first job for an independent grammar check."""
    x = bytearray(word)
    cursor = 0
    while x[cursor] in (8,9,10,11):
        cursor += 1
    if cell=="curtain":
        x[cursor] ^= 1
    elif cell=="phantom":
        x[cursor] ^= 2
    elif cell=="hinge":
        x[len(x)-delay-4] ^= 8 ^ (4+index//16%2)
    else:
        check(cell=="fuse","invalid first job")
        interrupted = index//16%2
        room = len(x)-9-delay
        count = max(k for k in range(12,33) if 4*k+2*interrupted*(k//4)<=room)
        cursor += 2
        for _ in range(count//2):
            cursor += 6 if x[cursor:cursor+2]==bytes([4,5]) else 4
        x[cursor+1] ^= 4 ^ (6 if index//4%4 in (1,2) else 7)
    return bytes(x)


def inspect_jobs(cell,groups,pairs,seen):
    """Independently check the crossing, the first jobs and all suffixes."""
    first = {name:{} for name in v9.PRIMARY}
    suffixes = []
    for i,(_,((x,a),(y,b))) in enumerate(pairs):
        check(a[:-1]==b[:-1] and 241<=len(x)<=255 and x.count(12)==y.count(12)==1,
              "invalid two-job history")
        pos = x.index(12)
        check(120<=pos<=127 and x[:pos+1]==y[:pos+1] and a[pos]==0,"wrong reset boundary")
        prefix,left,right = x[:pos],x[pos+1:],y[pos+1:]
        for segment in (prefix,left,right):
            check(segment not in seen,"job reused")
            seen.add(segment)
        check(v9.dense(prefix) and truth(prefix)==a[:pos] and
              truth(left)==a[pos+1:] and truth(right)==b[pos+1:],"job semantics")
        suffixes.append((cell,((left,a[pos+1:]),(right,b[pos+1:]))))
        pre = v9.PRIMARY[(i>>5)&3]
        j = ((i&31)<<6) + ((i>>12)<<5) + ((i>>7)&31)
        delay = (8,16,32,64)[j%4]
        check(prefix[-1-delay:-1]==bytes([8])*delay and j not in first[pre],
              "wrong first-job stratum")
        twin = other_member(prefix,pre,j,delay)
        labels = truth(twin)
        check(a[:pos-1]==labels[:-1] and a[pos-1]!=labels[-1],"first-job contrast")
        first[pre][j] = (pre,((prefix,a[:pos]),(twin,labels)))
    v9.inspect_pairs(v9.PRIMARY[PRIMARY.index(cell)],groups,suffixes)
    if len(groups)==8192:
        for name,rows in first.items():
            check(set(rows)==set(range(2048)),"incomplete crossing")
            specs = [{"delay":(8,16,32,64)[j%4]} for j in range(2048)]
            v9.inspect_pairs(name,specs,[rows[j] for j in range(2048)])


class Locked(v8.Locked):
    """Evaluate archived programs one tick at a time on both histories of every pair."""
    def __init__(self, groups, n, seen):
        check(len(groups) == len(CELLS)*n and
              all(g["cell"] == CELLS[i//n] for i, g in enumerate(groups)), "locked order")
        self.cells, self.n = CELLS, n
        self.labels = np.empty((len(groups), 2), np.int8)
        self.lengths = np.empty_like(self.labels,dtype=np.int16)
        # Pad with resets. Every verified controller emits zero at reset, so the
        # artificial suffix contributes no errors and no real tick is overwritten.
        self.x = np.full((255, 2*len(groups)), 12, np.uint8)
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
            if cell in v9.PRIMARY:
                v9.inspect_pairs(cell,groups[block],pairs)
            if cell in PRIMARY:
                inspect_jobs(cell,groups[block],pairs,seen)
            self.labels[block] = np.array([y[-1] for y in traces]).reshape(-1, 2)
            lengths = np.array(list(map(len, words)))
            check(lengths.max() <= (255 if cell in PRIMARY else 127) and
                  (cell not in v8.PRIMARY + v9.PRIMARY or lengths.min() >= 120),
                  "invalid history length")
            self.lengths[block] = lengths.reshape(-1, 2)
            for seq, dest, pad in ((words, self.x, b"\x0c"), (traces, self.y, b"\x00")):
                chunk = b"".join(x.ljust(255, pad) for x in seq)
                dest[:, 2*i*n:2*(i+1)*n] = np.frombuffer(chunk, np.uint8).reshape(-1, 255).T
        self.unknown = self.labels == 3


def archive(stream, panel, scores, tables):
    """Check the full first-error archive and all cell metrics, including tick counts."""
    n = panel.n * len(PRIMARY)
    counts = np.empty((len(scores), len(CELLS)), np.int64)
    bits = np.empty((2,len(scores), (n+7)//8), np.uint8)
    for i, (program, saved) in enumerate(zip(tables, scores, strict=True)):
        raw, totals, flags = panel.replay(program)
        check(stream.read(len(raw)) == raw, f"case record mismatch for table {i}")
        check(totals == saved, f"wrong counts for table {i}")
        counts[i] = flags.sum(axis=1)
        bits[0,i] = np.packbits(flags[-4:])
        bits[1,i] = np.packbits(flags[-8:-4])
    check(not stream.read(1), "extra case blocks")
    return counts, bits


def estimates(pair_ids, counts, bits, exact, n, families=PRIMARY):
    """Re-expand table IDs to the actual seed panel before comparing outcomes."""
    t, p = np.asarray(pair_ids).T
    seeds = len(t)
    limit = n * len(PRIMARY)
    totals = counts[:, [CELLS.index(c) for c in families]].sum(axis=1)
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


def gate(row,families=PRIMARY):
    w, t, l = (row[k] for k in ("wins", "ties", "losses"))
    n, d = w+t+l, w+l
    loss = _upper(l, n)
    lower = 1 - _upper(l, d) if d else None
    positive = row["crossed95"][0] > 0 and all(row["by_cell"][c] > 0 for c in families)
    return dict(strict=positive and w/n >= .8,
                consistent=positive and d/n >= .1 and w/d >= .8 and lower > .5 and loss <= .05,
                informative=d, win_share=w/d if d else None, loss_upper95=loss, win_lower95=lower)


def disjoint_archives(seen):
    """Compare full V10 histories to each previously sealed split one at a time."""
    checked = 0
    for version in range(2, 10):
        root = ROOT / "runs" / f"v{version}"
        receipt = read(root / "receipt.json")["sha256"]
        for split_name in ("development", "validation", "locked"):
            path = root / (split_name + ".json.gz")
            check(receipt[path.name] == digest(path), f"unbound earlier split {path}")
            groups = read(path)
            check(seen.isdisjoint(bytes(w) for g in groups for w in g["words"]),
                  f"V10 history reused from {path}")
            checked += 2*len(groups)
            del groups
    return checked


def decision(panel, ids, ordered, winner, counts, bits, exact, n, report, saved, intervals, families=PRIMARY):
    peers = PANELS[panel][1:]
    check(set(report) == set(saved["gates"]) == set(FOCAL), "wrong comparison budgets")
    gates, points = {}, {}
    for b in FOCAL:
        check(set(report[b]) == set(saved["gates"][b]) == set(peers), "wrong comparators")
        gates[b], points[b] = {}, {}
        for peer in peers:
            label = f"{panel}/{b}/{peer}"
            pair_ids = [(ids[s][b]["targeted"], ids[s][b][peer]) for s in ordered]
            result = estimates(pair_ids, counts, bits, exact, n, families)
            doc = report[b][peer]
            check((doc["candidate"], doc["comparator"], doc["metric"]) ==
                  ("targeted", peer, "complete"), f"{label} mismatched contrast")
            result.update(intervals.bounds(pair_ids))
            compare(doc, result, label)
            points[b][peer], gates[b][peer] = result, gate(result,families)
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
    start, freeze = read(run / "start.json"), read(ROOT / "configs/freeze-v10.json")
    cfg = start["config"]
    check(start["mode"] == "locked" and cfg["version"] == 10 and
          cfg == read(ROOT / "configs/balance-v10.json"), "not a registered v10 run")
    check(freeze["time"] <= start["started"] and freeze["files"] == start["files"],
          "registration mismatch")
    required = {"configs/balance-v10.json", "PROTOCOL-v10.md", "docs/v10-cohort.md",
                "delta/campaign.py", "delta/replay.py", "delta/stats.py", "delta/cohort.py",
                "balance/campaign.py", "balance/stats.py", "balance/replay.py", "balance/practice.py",
                "balance/cohort.py", "balance/batch.py", "apex/replay.py", "prism/replay.py", "tools/verify_v2.py"}
    required.update(f"runs/v{i}/receipt.json" for i in range(2, 10))
    check(required <= set(freeze["files"]), "incomplete source registration")
    for path, expected in freeze["files"].items():
        check(digest(ROOT / path) == expected, f"modified source {path}")
    saved, acquisition = read(run / "selection.json"), read(run / "acquisition.json")
    check(acquisition["selection"] == files["selection.json"] and
          saved["time"] <= acquisition["time"] <= receipt["finished"], "unbound validation choice")
    ids = set(map(str, cfg["seeds"]))
    check(cfg["seeds"] == list(range(90001, 94097)) and cfg["locked"]["n"] == 8192 and
          tuple(cfg["budgets"]) == BUDGETS and tuple(map(str, cfg["focal"])) == FOCAL and
          cfg["dev_seeds"] == list(range(11001, 11257)) and
          cfg["development"]["n"] == 256 and cfg["validation"]["n"] == 1536 and
          cfg["bootstrap"] == 2000 and cfg["bootstrap_seed"] == 100624717 and
          cfg["gate"] == dict(gain=.1, absolute=.9, loss=.02, bytes=512) and
          cfg["primary"] == 1 and list(cfg["panels"]) == list(PANELS), "wrong design")
    for panel, arms in PANELS.items():
        spec = cfg["panels"][panel]
        check(tuple(spec["arms"]) == arms and spec["common"] == COMMON[panel] and
              set(saved[panel]["seeds"]) == ids, f"{panel} design mismatch")
    check(set(saved["checkpoints"]) == ids, "validation checkpoint set")
    for s in ids:
        cp = read(run / s / "checkpoint.json")
        expected = {k: files[f"{s}/{k}"] for k in ("costs.json.gz", "labels.json.gz", "models.bin.gz")}
        check(str(cp["seed"]) == s and cp["sha256"] == expected and
              start["started"] <= cp["time"] <= saved["time"] and
              saved["checkpoints"][s] == files[f"{s}/checkpoint.json"],
              f"{s} invalid checkpoint binding")
    return cfg, saved, len(files)


def slots(run, seeds, ids, registry, saved, validation, seen):
    ordered = list(map(str, seeds))
    check(set(ids) == set(PANELS) and all(set(index) == set(ordered) for index in ids.values()),
          "incomplete table index")
    predictor = Predictor()
    check(predictor.receipt==read(run/"practice.json"),"rehearsal profile mismatch")
    check(seen.isdisjoint(predictor.words),"overlap with rehearsal")
    seen.update(predictor.words)
    checks = {p: {b: dict(unchanged=0, repaired=0, both_exact=0, lost_exact=0, both_wrong=0)
                  for b in FOCAL} for p in PANELS}
    transitions = {p: {b: {} for b in FOCAL} for p in STRUCTURED}
    stress_matches = 0
    held, cache = {p: [] for p in PANELS}, {}
    for seed, s in zip(seeds, ordered):
        folder = run / s
        log, costs = read(folder / "labels.json.gz"), read(folder / "costs.json.gz")
        check(set(log) == set(costs) == set(PANELS), f"{s} panel set")
        raw = gzip.decompress((folder / "models.bin.gz").read_bytes())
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
                        if supported and b==1:
                            check(outcome not in ("lost_exact","repaired"),"one-replay ceiling")
                        tally = transitions[panel][str(b)]
                        key = f"{a}->{z}"
                        tally[key] = tally.get(key, 0) + 1
            check({a:index["1"][a] for a in val}==saved[panel]["seeds"][s],
                  f"{s}/{panel} validation controller mismatch")
            held[panel].append(val)
        check(pos == len(raw), f"{s} trailing controller bytes")
        if (seed-seeds[0]+1)%512==0:
            print("Independent purchase check",seed-seeds[0]+1,file=sys.stderr,flush=True)
    check({str(i):v for i,v in cache.items()}==saved["tables"],"validation replay mismatch")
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
    prior_episodes = disjoint_archives(seen | practice_bank(v9.Predictor())[1])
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
    def verify_suite(prefix,families,data):
        report = read(run / (prefix+"contrast.json"))
        verdict = read(run / (prefix+"decision.json"))
        check(set(report) == set(verdict) == set(PANELS), "incorrect reported panels")
        ordered = list(map(str, cfg["seeds"]))
        intervals = Intervals(data, locked.n, len(ordered), cfg["bootstrap"], cfg["bootstrap_seed"])
        return {p:decision(p,ids[p],ordered,winners[p],counts,data,registry.exact,
                           locked.n,report[p],verdict[p],intervals,families) for p in PANELS}
    ordered = list(map(str,cfg["seeds"]))
    panels = verify_suite("",PRIMARY,bits[0])
    replication = verify_suite("replication-",v9.PRIMARY,bits[1])
    per_seed = sum(map(len, PANELS.values()))
    return dict(files=files, seeds=len(ordered), distinct=registry.used,
                model_slots=len(ordered)*len(BUDGETS)*per_seed, locked_groups=len(locked.labels),
                validation_replays=len(ordered)*(per_seed-len(PANELS)), panels=panels, replication=replication,
                common_predictor_recomputed=True, random_splits_checked=True,
                peak_splits_checked=True, entropy_splits_checked=True, myopic_splits_checked=True,
                local_splits_checked=True, targeted_splits_checked=True,
                singleton_fallback_checked=True, focal_changes=checks,
                stress_in_contract=stress_matches, rank_transitions=transitions,
                planned_devices=len(ordered)*len(STRUCTURED)*4, planned_joint_map_checks=True,
                guarded_splits_checked=True,practice_profiles_checked=576,
                purchases=len(ordered)*per_seed*2*max(BUDGETS),
                replicated=all(suite[p]["consistent"] for suite in (panels,replication)
                               for p in ("pulse","blackout")),
                universal=all(p["consistent"] for suite in (panels,replication) for p in suite.values()),
                prior_histories_checked=prior_episodes,
                intervals_recomputed=True, binomial_bounds_recomputed=True,
                locked_source="independent stepwise replay including tick accuracy")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v10")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.run), indent=2))
    except (ValueError, TypeError, KeyError, IndexError, OSError, EOFError) as error:
        parser.exit(1, f"v10 audit failed: {error}\n")
