"""Buy terminal probes for complete updates. No reference, test or domain imports."""
from functools import lru_cache
from itertools import permutations, product
from random import Random

import numpy as np

from challenge.learn import (ACCESS, EDGES, PROBES, TREE, compile_rows, plan,
                             probe_word)
from frontier.replay import acquire, legacy

ARMS = ("targeted", "weighted", "frontier", "predictive", "random", "joint", "prior",
        "refit", "matched")


@lru_cache(None)
def catalog(signatures):
    """General sparse writes and signed permutations, optionally guarded."""
    columns = tuple(zip(*signatures))
    guard, = [j for j,c in enumerate(columns) if len(set(c)) == 2]
    data = [j for j in range(len(columns)) if j != guard]
    binary = columns[guard]
    n = len(signatures)
    weights = {}

    def add(cols, mass):
        key = tuple(zip(*cols))
        weights[key] = max(weights.get(key, 0), mass)

    def invert(col):
        return tuple({1:2, 2:1, 3:3}[x] for x in col)

    add(columns, 64)
    for j, col in enumerate(columns):
        for v in sorted(set(col)):
            out = list(columns)
            out[j] = (v,) * n
            add(out, 16)
    flags = [binary, invert(binary)] + [(v,) * n for v in sorted(set(binary))]
    for order in permutations(data):
        for signs in product((False, True), repeat=len(data)):
            out = list(columns)
            for j, source, neg in zip(data, order, signs):
                out[j] = invert(columns[source]) if neg else columns[source]
            for active in [None, *sorted(set(binary))]:
                change = list(out)
                if active is not None:
                    for j in data:
                        change[j] = tuple(a if g == active else b for a,b,g in
                                          zip(out[j], columns[j], binary))
                for flag in flags:
                    change[guard] = flag
                    add(change, 4 if active is not None else 1)
    programs = sorted(weights, key=lambda k: -weights[k])
    return np.array(programs,dtype=np.uint8), np.array([weights[k] for k in programs])


@lru_cache(None)
def acquisition_mass(signatures):
    """Prefer conditional updates that use and consume a binary channel."""
    rules, weights = catalog(signatures)
    source = np.array(signatures)
    guard, = [j for j,c in enumerate(source.T) if len(set(c)) == 2]
    bits = source[:,guard]
    data = [j for j in range(source.shape[1]) if j != guard]
    changed = (rules[:,:,data] != source[:,data]).any(axis=2)
    a,b = (changed[:,bits == y].any(axis=1) for y in sorted(set(bits)))
    fixed = (rules[:,:,guard] == rules[:,0:1,guard]).all(axis=1)
    consumed = (changed & (rules[:,:,guard] != bits)).any(axis=1)
    return weights * np.where((a ^ b) & fixed & consumed, 4, 1)


@lru_cache(4096)
def infer(signatures, ids, strategy):
    """Expected reduction in wrong successor rows after one actual reply."""
    rules, weights = catalog(signatures)
    if len(ids) == 1:
        return np.zeros(rules.shape[1:])
    candidates = rules[list(ids)]
    mass = weights if strategy == "joint" else acquisition_mass(signatures)
    w = mass[list(ids)]
    votes = [candidates == y for y in (1,2,3)]
    gini = 1 - sum(np.average(v, axis=0, weights=w)**2 for v in votes)
    if strategy != "targeted":
        return gini.round(12)
    # A wrong successor is counted once even if multiple coordinates differ.
    # Candidate 0 is the current fit. Under reply y the first survivor wins.
    loss = (candidates[:,None] != candidates[None,:]).any(axis=-1).sum(axis=-1)
    current = w @ loss[:,0]
    remaining = sum(np.einsum("aij,aij->ij", v*w[:,None,None], loss[:,v.argmax(axis=0)])
                    for v in votes)
    return ((current - remaining)/w.sum() + 0.01*gini).round(12)


def query(strategy, ask, seed, signatures, initial, budgets):
    rules, weights = catalog(signatures)
    options = [(s,e,j) for s,e in EDGES for j in range(3)
               if j not in initial.get((s,e), {})]
    Random(seed ^ 0x51A7).shuffle(options)
    active = {e:np.arange(len(weights)) for e in range(9)}
    scores = {}

    def observe(s,e,j,y):
        ids = active[e]
        active[e] = ids[rules[ids,s,j] == y]
        if not len(active[e]):
            raise ValueError("no compatible joint rule")

    def priority(item):
        s,e,j = item
        return scores[e][s,j]

    for (s,e), labels in initial.items():
        for j,y in labels.items():
            observe(s,e,j,y)
    order, ledger = [], []
    if strategy == "refit":
        # Obtain an independent Weighted transcript. Fit only on its prefix
        # at each snapshot. No candidate receives the other arms' replies.
        _, log = acquire("weighted", ask, seed, signatures, initial, budgets)
        order, ledger = log["order"], log["labels"]
    else:
        for e in active:
            scores[e] = infer(signatures, tuple(active[e]), strategy)
    results = {}
    for cost in range(1, 2*max(budgets)+1):
        if strategy == "refit":
            s,e,j = order[cost-1]
            observe(s,e,j,ledger[cost-1][1])
        else:
            item = max(options, key=priority)
            options.remove(item)
            order.append(list(item))
            s,e,j = item
            observe(s,e,j,ask(probe_word((s,e),j),ledger))
            scores[e] = infer(signatures, tuple(active[e]), strategy)
        if cost % 2 == 0 and cost//2 in budgets:
            winners = {x:rules[ids[0]].tolist() for x,ids in active.items()}
            results[cost//2] = {(i,x):(tuple(winners[x][i]), ()) for i,x in EDGES}
    return results, {"order":order, "labels":ledger}


def fit(answer, seed, budgets, arms=ARMS):
    if not budgets or min(budgets)<1 or max(budgets)>54 or not set(arms)<=set(ARMS):
        raise ValueError("invalid replay design")
    def ask(word, ledger):
        y = answer(word)
        if y not in (1,2,3):
            raise ValueError("invalid terminal reply")
        ledger.append([list(word), y])
        return y
    common = []
    labels = [[ask(p+q, common) for q in (*PROBES, (11,))] for p in ACCESS]
    signatures = tuple(tuple(row[:3]) for row in labels)
    actions = [(a,b,x) for a,b,_,x in labels]
    base, pool, screen = plan(seed)
    seen = {edge:dict(enumerate(signatures[t])) for edge,t in TREE.items()}
    for edge in base:
        seen[edge] = {j:ask(probe_word(edge,j),common) for j in range(3)}
    for edge in pool:
        j = screen[edge]
        seen[edge] = {j:ask(probe_word(edge,j),common)}
    results = {b:{} for b in budgets}
    receipt = {"common":common, "arms":{}}
    for arm in arms:
        if arm == "predictive":
            models, log = legacy(arm, ask, signatures, seen, pool, screen, set(), budgets)
        elif arm in ("targeted","joint","refit","matched"):
            models, log = query(arm, ask, seed, signatures, seen, budgets)
        else:
            policy = "targeted" if arm == "frontier" else arm
            models, log = acquire(policy, ask, seed, signatures, seen, budgets)
        for b in budgets:
            results[b][arm] = compile_rows(signatures, actions, models[b])
        receipt["arms"][arm] = log
    return results, receipt
