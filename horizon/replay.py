"""Select terminal observations. No access to the task, evaluation or device key."""
from functools import lru_cache
from random import Random

import numpy as np

from challenge.learn import ACCESS, EDGES, PROBES, TREE, compile_rows, plan, probe_word
from focus.replay import catalog, infer
from pinpoint.replay import candidates, compile_prediction, consistent, partitions, rank

ARMS = ("targeted", "entropy", "previous", "peak", "random")
COMMON = {"calibration":81, "shuffled":81, "cold":72, "standard":153, "lean":99}


def schedule(seed, panel):
    """Trusted setup uses a separate interface on the three calibration panels."""
    if panel not in COMMON:
        raise ValueError("unknown panel")
    historical = panel in ("standard", "lean")
    tree = {edge:i for edge,i in TREE.items() if historical or edge[1] != 4}
    initial = []
    if historical:
        base,pool,screen = plan(seed)
        initial = [(s,e,j) for s,e in base for j in range(3)]
        if panel == "standard":
            initial += [(s,e,screen[s,e]) for s,e in pool]
    elif panel != "cold":
        rng = Random(seed)
        for e in range(9):
            s = rng.choice([s for s in range(18) if (s,e) not in tree])
            initial.append((s,e,rng.randrange(3)))
    return tree,initial


class Horizon:
    """Exact adaptive splits of the highest-mass programs, through two checkpoints."""

    def __init__(self, rules, programs):
        self.rules = rules
        self.programs = programs
        # A query and its relabelings are the same partition for planning.
        votes, mapping = partitions(rules,programs)
        def masks(row):
            return tuple(sorted(sum(1 << int(i) for i in np.flatnonzero(row==v))
                                for v in np.unique(row)))
        keys = [masks(row) for row in votes]
        self.tests = tuple(dict.fromkeys(keys))
        self.lookup = {q:keys[k] for q,k in mapping.items()}
        # Number of differing successor states for each pair of programs.
        states = rules[programs]
        self.errors = (states[:,None]!=states[None,:]).any(-1).sum((-1,-2))
        self.cache = {}
        self.splits = {}

    def loss(self, mask):
        # posterior ties use the very same first surviving program as deployment
        first = (mask & -mask).bit_length()-1
        return sum(int(d) for i,d in enumerate(self.errors[first]) if mask & (1<<i))

    def choices(self, mask, depth, protect):
        """Lexicographic return per first partition. Each branch adapts independently."""
        key = mask,depth,protect[0]&mask,protect[1]&mask
        if key in self.cache:
            return self.cache[key]
        values = {}
        for test in self.tests:
            branches = tuple(k & mask for k in test if k & mask)
            if len(branches) < 2:
                continue
            now = later = retained = risk = 0
            for k in branches:
                if k.bit_count() == 1 or depth == 1:
                    a,b,c,r = 1,1,0,0
                    # A singleton stays correct for every later purchase.
                    if depth > 1 and k & protect[1]:
                        c += 1
                    if depth == 4 and k & protect[0]:
                        c += 1
                else:
                    a,b,c,r = max(self.choices(k,depth-1,protect).values())
                if depth in (1,3):
                    # The response just purchased closes a replay unit.
                    now += 1
                    later += a
                    retained += int(bool((k & -k) & protect[int(depth==1)]))
                    risk -= self.loss(k)
                else:
                    now += a
                    later += b
                    risk += r
                retained += c
            values[test] = (now,later,retained,risk)
        if not values:
            raise ValueError("incompatible program signatures")
        self.cache[key] = values
        return values


@lru_cache(maxsize=8)
def library(sig, historical):
    rules,_ = catalog(sig)
    tree,_ = schedule(0,"lean" if historical else "cold")
    initial = {edge:dict(enumerate(sig[t])) for edge,t in tree.items()}
    programs,mass = candidates(sig,consistent(sig,initial))
    # Compute once for the immutable predictor. A transcript only removes rows.
    top = np.flatnonzero(mass==mass.max())
    return rules,programs,mass,top,Horizon(rules,programs[top])


def vote_columns(lib, ids):
    """Memoize large or shared vote matrices without caching any replies."""
    rules, programs, _, _, tree = lib
    key = ids.tobytes()
    if key not in tree.splits:
        if len(tree.splits) >= 192:
            tree.splits.clear()
        tree.splits[key] = partitions(rules,programs[ids])
    return tree.splits[key]


def recoverable(menu,lib,ids):
    """Which modal programs could a greedy splitter already identify?

    Roll out its deterministic policy on synthetic branches only. Once a
    branch has a unique leading program it stays the leader on its own
    responses. This requires no charged replies or comparator transcript.
    """
    rules,programs,mass,top,_ = lib
    if np.count_nonzero(mass[ids]==mass.max()) < 2:
        return (0,0)
    votes,mapping = vote_columns(lib,ids)
    order = list(dict.fromkeys(mapping[q] for q in menu if q in mapping))
    votes = votes[order]
    weights = mass[ids]
    codes = {int(i):1<<j for j,i in enumerate(top)}
    protected = [0,0]

    def visit(rows, step):
        leaders = rows[weights[rows]==mass.max()]
        if not len(leaders):
            return
        bit = codes[int(ids[leaders[0]])]
        if step in (2,4):
            protected[step//2-1] |= bit
        if step==4:
            return
        if len(leaders)==1:
            if step<2:
                protected[0] |= bit
            protected[1] |= bit
            return
        block = votes[:,rows]
        greedy = rank(block,weights[rows],False,True).argmax()
        for reply in np.unique(votes[greedy,leaders]):
            visit(rows[block[greedy]==reply],step+1)

    visit(np.arange(len(ids)),0)
    return tuple(protected)


def choose(strategy, menu, valid, sig, lib, ids, cost, protect):
    rules, programs, mass, top, tree = lib
    if strategy == "random":
        return menu[0]
    if len(ids) == 1:
        # Preserve the V5 fallback when no viable programs disagree.
        scores = [infer(sig,tuple(np.flatnonzero(r)),"matched") for r in valid]
        return max(menu,key=lambda q:scores[q[1]][q[0],q[2]])
    votes,mapping = vote_columns(lib,ids)
    weights = mass[ids]
    if strategy == "previous":
        scores = rank(votes,weights,cost%2==1,False)
    else:
        scores = rank(votes,weights,False,True)
    def gini(q):
        return scores[mapping[q]] if q in mapping else -1
    if strategy in ("entropy","previous"):
        return max(menu,key=gini)
    modes = weights==weights.max()
    if modes.sum() <= 1:
        return max(menu,key=gini)
    if strategy == "peak":
        splits = rank(votes[:,modes],np.ones(modes.sum(),np.int64),False,True)
        return max(menu,key=lambda q:(splits[mapping[q]],gini(q)) if q in mapping else (-1,-1))
    modal_ids = ids[modes]
    if weights.max() != mass.max():
        # If the original modes were refuted, replan on the surviving tier.
        tree = Horizon(rules,programs[modal_ids])
        mask = (1<<len(modal_ids))-1
        protect = (0,0)
    else:
        mask = sum(1<<int(i) for i in np.flatnonzero(np.isin(top,ids)))
    depth = 5-cost if cost<=4 else (2 if cost%2 else 1)
    choices = tree.choices(mask,depth,protect if cost<=4 else (0,0))
    return max(menu,key=lambda q:(choices.get(tree.lookup.get(q),(-1,-1,0)),gini(q)))


def fit(anchor, device, seed, budgets, panel, arms=ARMS):
    """Only the runner can translate or score the device-side event IDs."""
    tree,initial = schedule(seed,panel)
    if (not budgets or min(budgets)<1 or max(budgets)>54 or not arms or
            not set(arms)<=set(ARMS)):
        raise ValueError("invalid experiment")
    log = {"common":[],"arms":{}}
    def ask(word, ledger, coord=None):
        y = anchor(word) if coord is None else device(coord)
        if y not in (1,2,3):
            raise ValueError("invalid terminal answer")
        ledger.append([list(word),y])
        return y
    common = log["common"]
    labels = [[ask(p+q,common) for q in (*PROBES,(11,))] for p in ACCESS]
    sig = tuple(tuple(row[:3]) for row in labels)
    actions = [(a,b,x) for a,b,_,x in labels]
    observations = {edge:dict(enumerate(sig[t])) for edge,t in tree.items()}
    for s,e,j in initial:
        observations.setdefault((s,e),{})[j] = ask(probe_word((s,e),j),common,(s,e,j))
    menu = [(s,e,j) for s,e in EDGES for j in range(3) if j not in observations.get((s,e),{})]
    Random(seed ^ 0x51A7).shuffle(menu)
    lib = library(sig,panel in ("standard","lean"))
    rules,programs,mass = lib[:3]
    valid = consistent(sig,observations)
    start = np.flatnonzero(valid[np.arange(9),programs].all(1))
    if not len(start):
        raise ValueError("no consistent device assignment")
    results = {b:{} for b in budgets}
    for arm in arms:
        valid_rows = valid.copy()
        ids,options = start,menu.copy()
        order,ledger,remaining = [],[],[len(ids)]
        protect = recoverable(menu,lib,ids) if arm=='targeted' else (0,0)
        for cost in range(1,2*max(budgets)+1):
            item = choose(arm,options,valid_rows,sig,lib,ids,cost,protect)
            options.remove(item)
            order.append(list(item))
            s,e,j = item
            y = ask(probe_word((s,e),j),ledger,item)
            valid_rows[e] &= rules[:,s,j]==y
            ids = ids[valid_rows[e,programs[ids,e]]]
            if not len(ids):
                raise ValueError("no consistent device assignment")
            remaining.append(len(ids))
            if cost%2==0 and cost//2 in budgets:
                winner = programs[ids[mass[ids].argmax()]]
                results[cost//2][arm] = compile_rows(sig,actions,compile_prediction(rules,winner))
        log["arms"][arm] = dict(order=order,labels=ledger,remaining=remaining)
    return results,log
