"""Learn from charged terminal questions. No simulator, layout or reference imports."""
from collections import Counter
from functools import lru_cache
from random import Random

import numpy as np

from challenge.learn import (ACCESS, EDGES, PROBES, TREE, compile_rows,
                             hypotheses, plan, predict, probe_word)

LEGACY = ("predictive", "previous", "shortest", "adaptive", "coverage")
ARMS = ("targeted", "predictive", "random", "uncertainty", "previous",
        "shortest", "adaptive", "coverage", "weighted", "paired", "prior")


@lru_cache(None)
def committee(signatures, j):
    """Acquisition prior over the *existing*, ordered prediction rules.

    Give short channel transformations and sparsely gated changes more
    weight. No operation ID, rule identity from the task, or held-out
    example enters the prior. Each prediction vector occurs just once.
    """
    columns = tuple(zip(*signatures))
    own = columns[j]
    values = set(own)
    source = {c for c in columns if set(c) <= values}
    maps = source | {tuple({1: 2, 2: 1, 3: 3}[x] for x in c) for c in source}
    constants = {(v,) * len(own) for v in values}
    gated = {tuple(a if g == on else b for a, b, g in zip(col, own, guard))
             for guard in columns if len(set(guard)) == 2
             for on in set(guard) for col in maps}
    rules = hypotheses(signatures, j, "conditional")
    prior = [64000 if r == own else 16000 if r in constants else 4000 if r in maps
             else 3000 if r in gated else 1 for r in rules]
    return np.array(rules, dtype=np.uint8), np.array(prior, dtype=np.int64)


def choose(signatures, e, j, samples, available, policy):
    """Score the remaining questions for one event and signature coordinate."""
    rules, weights = committee(signatures, j)
    valid = np.ones(len(rules), dtype=bool)
    for i, label in samples.items():
        valid &= rules[:, i] == label
    candidates, prior = rules[valid], weights[valid]
    if not len(candidates):
        raise ValueError("no consistent rule")
    if len(candidates) == 1:
        return {i: 0.0 for i in available}
    if policy == "uncertainty":
        # Expected fraction of distinct rules eliminated by one answer.
        score = 1 - sum(((candidates == v).mean(axis=0))**2 for v in (1, 2, 3))
    elif policy == "weighted":
        score = 1 - sum(((prior @ (candidates == v)) / prior.sum())**2 for v in (1, 2, 3))
    else:
        # Refit uses the first consistent rule. A good question challenges
        # that choice and many of its immediate replacements at once.
        mass = np.cumsum(prior)
        earlier = mass[-1] - mass
        score = np.zeros(len(signatures), dtype=np.int64)
        for v in (1, 2, 3):
            votes = candidates == v
            chance = prior @ votes
            removed = earlier @ (~votes)
            score += chance * removed
        score = score / (mass[-1] * (mass[-1] + earlier.sum()))
    return {i: round(float(score[i]), 12) for i in available}


def prioritize(signatures, seen):
    """A stronger random-acquisition control also uses the prior at deployment fit."""
    columns = {}
    for e in range(9):
        for j in range(3):
            rules, prior = committee(signatures,j)
            valid = np.ones(len(rules), dtype=bool)
            for (s,event), sample in seen.items():
                if event == e and j in sample:
                    valid &= rules[:, s] == sample[j]
            if not valid.any():
                raise ValueError("no consistent prior rule")
            columns[e,j] = rules[(prior*valid).argmax()]
    return {(s,e):(tuple(int(columns[e,j][s]) for j in range(3)), ()) for s,e in EDGES}


def acquire(policy, answer, seed, signatures, initial, counts):
    """Inspect only current evidence. Recompute one affected column per response."""
    options = [(s, e, j) for s, e in EDGES for j in range(3)
               if j not in initial.get((s, e), {})]
    Random(seed ^ 0x51A7).shuffle(options)
    seen = {edge:dict(v) for edge,v in initial.items()}
    ranks = {}
    def refresh(e, j):
        samples = {s:vals[j] for (s, event),vals in seen.items() if event == e and j in vals}
        available = [s for s in range(len(ACCESS)) if s not in samples]
        if policy in ("random","prior") or not available:
            return
        ranks.update({(s,e,j):score for s,score in
                      choose(signatures,e,j,samples,available,policy).items()})
    for event in range(9):
        for col in range(3):
            refresh(event, col)
    result, ledger, order = {}, [], []
    for cost in range(1, 2*max(counts)+1):
        item = options[0] if policy in ("random","prior") else max(options, key=ranks.get)
        s,e,j = item
        options.remove(item)
        order.append(list(item))
        seen.setdefault((s,e), {})[j] = answer(probe_word((s,e),j), ledger)
        refresh(e,j)
        if cost % 2 == 0 and cost//2 in counts:
            result[cost//2] = (prioritize if policy == "prior" else predict)(signatures, seen)
    return result, {"order":order, "labels":ledger}


def legacy(policy, answer, signatures, initial, pool, screen, residual, counts):
    """Same screened edge policies as v2. Only the two missing labels are bought."""
    seen = dict(initial)
    remaining, order, ledger, result = pool[:], [], [], {}
    ranks = {}
    for count in range(1, max(counts)+1):
        if policy == "paired":
            def score(edge):
                s,e = edge
                for j in range(3):
                    if j != screen[edge] and (e,j) not in ranks:
                        sample = {i:v[j] for (i,x),v in seen.items() if x == e and j in v}
                        ranks[e,j] = choose(signatures,e,j,sample,
                                           [i for i in range(len(ACCESS)) if i not in sample], "targeted")
                return sum(ranks[e,j][s] for j in range(3) if j != screen[edge])
            edge = max(remaining, key=score)
            for j in range(3):
                ranks.pop((edge[1],j), None)
        elif policy in ("previous", "adaptive"):
            model = predict(signatures, seen)
            def priority(edge):
                value = sum(g for j,g in enumerate(model[edge][1]) if j != screen[edge])
                return (int(policy == "previous" and edge in residual), round(value, 12),
                        -len(probe_word(edge, screen[edge])))
            edge = max(remaining, key=priority)
        elif policy == "shortest":
            edge = min(remaining, key=lambda x:(x not in residual,
                       len(probe_word(x, screen[x])) if x in residual else 0))
        elif policy == "coverage":
            usage = Counter(e for _,e in order)
            edge = min(remaining, key=lambda x:usage[x[1]])
        else:
            edge = remaining[0]
        order.append(list(edge))
        remaining.remove(edge)
        seen[edge] = {j:seen[edge][j] if j == screen[edge]
                      else answer(probe_word(edge,j), ledger) for j in range(3)}
        if count in counts:
            result[count] = predict(signatures, seen)
    return result, {"order":order, "labels":ledger}


def fit(answer, seed, budgets, arms=ARMS):
    if not budgets or min(budgets) < 1 or max(budgets) > 54 or not set(arms) <= set(ARMS):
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
    prior = predict(signatures, seen)
    residual = set()
    for edge in pool:
        j = screen[edge]
        value = ask(probe_word(edge,j),common)
        seen[edge] = {j:value}
        if value != prior[edge][0][j]:
            residual.add(edge)
    results = {b:{} for b in budgets}
    receipt = {"common":common, "arms":{}}
    for arm in arms:
        if arm in LEGACY or arm == "paired":
            models, log = legacy(arm, ask, signatures, seen, pool, screen, residual, budgets)
        else:
            models, log = acquire(arm, ask, seed, signatures, seen, budgets)
        for b in budgets:
            results[b][arm] = compile_rows(signatures, actions, models[b])
        receipt["arms"][arm] = log
    return results, receipt
