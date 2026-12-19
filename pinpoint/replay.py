"""Whole-program discrimination with the same terminal-only interface as V4."""
from functools import lru_cache
from itertools import product
from random import Random

import numpy as np

from challenge.learn import ACCESS, EDGES, PROBES, TREE, compile_rows, plan, probe_word
from focus.replay import catalog, infer, query
from frontier.replay import acquire, legacy

LEAN = ("targeted","matched","previous","refit","entropy","random","steer")
STANDARD = LEAN + ("weighted","predictive")


@lru_cache(None)
def primitives(signatures):
    """Identify elementary maps by their effects on the observed signature grid."""
    source = np.asarray(signatures)
    rules, _ = catalog(signatures)
    g, = [j for j,c in enumerate(source.T) if len(set(c)) == 2]
    x,y = [j for j in range(source.shape[1]) if j != g]
    rest = source[ACCESS.index(())][g]
    on = source[:,g] != rest
    kinds = {}
    for index,rule in enumerate(rules):
        changed = np.flatnonzero((rule != source).any(axis=0))
        if len(changed) == 0:
            kinds[index] = "identity"
        elif len(changed) == 1 and len(set(rule[:,changed[0]])) == 1:
            kinds[index] = "write"
        elif np.array_equal(rule[~on],source[~on]) and (rule[:,g] == rest).all():
            output = rule[on][:,[x,y]]
            original = source[on][:,[x,y]]
            if np.array_equal(output,original[:,::-1]):
                kinds[index] = "swap"
            elif (original != output).any(axis=0).sum() == 1:
                # Signed permutations from the V4 catalog preserve missing values.
                kinds[index] = "invert"

    # ACCESS already supplies the tree edges. Re-running every multi-step
    # probe from all anchors must reproduce the defining response column.
    lookup = {row:i for i,row in enumerate(signatures)}
    nxt = {k:np.array([lookup[tuple(row)] for row in rules[k]]) for k in kinds}
    constraints = []
    for j,probe in enumerate(PROBES):
        if len(probe) == 1:
            continue
        readout = PROBES.index(probe[-1:])
        path = probe[:-1]
        compatible = set()
        for sequence in product(kinds,repeat=len(path)):
            ids = np.arange(len(source))
            for k in sequence:
                ids = nxt[k][ids]
            if np.array_equal(source[ids,readout],source[:,j]):
                compatible.add(sequence)
        constraints.append((path,compatible))
    return kinds,constraints


def consistent(signatures, initial):
    rules, weights = catalog(signatures)
    valid = np.ones((9,len(weights)),bool)
    for (s,e),sample in initial.items():
        for j,answer in sample.items():
            valid[e] &= rules[:,s,j] == answer
    return valid


def candidates(signatures, valid):
    """Enumerate injective event assignments. No fixed mapping of names to rules."""
    kinds,constraints = primitives(signatures)
    allowed = [[k for k in kinds if row[k]] for row in valid]
    for path,compatible in constraints:
        ok = [ks for ks in compatible if all(k in allowed[e] for e,k in zip(path,ks))]
        for j,e in enumerate(path):
            allowed[e] = sorted({ks[j] for ks in ok})
    programs = [assign for assign in product(*allowed)
                if len(set(assign)) == len(assign) and all(
                    tuple(assign[e] for e in path) in allowed_pairs
                    for path,allowed_pairs in constraints)]
    # Reward coverage of independent operation families and a complete
    # vocabulary of writes on the binary channel. Neither assigns an opcode.
    rules,_ = catalog(signatures)
    source = np.asarray(signatures)
    guard, = [j for j,c in enumerate(source.T) if len(set(c)) == 2]
    binary = {k for k,v in kinds.items() if v == "write" and
              np.all(rules[k,:,guard] == rules[k,0,guard])}
    mass = [4**(len({kinds[k] for k in p}) + int(binary.issubset(p))) for p in programs]
    return np.asarray(programs,dtype=int), np.asarray(mass,dtype=np.int64)


def partitions(rules, programs):
    """Collapse queries inducing identical vote columns before lookahead."""
    vectors, mapping = {}, {}
    for e in np.flatnonzero(np.ptp(programs,axis=0)):
        values = rules[programs[:,e]].reshape(len(programs),-1)
        for column in np.flatnonzero(np.ptp(values,axis=0)):
            s,j = divmod(int(column),3)
            key = values[:,column].tobytes()
            mapping[s,int(e),j] = vectors.setdefault(key,len(vectors))
    votes = np.frombuffer(b"".join(vectors),np.uint8).reshape(len(vectors),len(programs))
    return votes,mapping


def rank(votes,mass,two,entropy):
    """Total posterior mass recoverable by MAP at leaves of the best depth-1/2 tree."""
    parts = votes[:,None,:] == np.array([1,2,3])[None,:,None]
    counts = (parts @ mass)
    disagreement = mass.sum()**2 - (counts**2).sum(axis=1)
    if entropy:
        return disagreement
    weighted = parts * mass
    if two:
        rewards = np.zeros(len(votes),np.int64)
        for i,row in enumerate(parts):
            for ids in row:
                if ids.any():
                    rewards[i] += weighted[:,:,ids].max(axis=2).sum(axis=1).max()
    else:
        rewards = weighted.max(axis=2).sum(axis=1)
    return rewards * (mass.sum()**2 + 1) + disagreement


def pick(rules, programs, mass, options, two, strategy):
    votes,mapping = partitions(rules,programs)
    score = rank(votes,mass,two,strategy=="entropy")
    return max(options,key=lambda q:score[mapping[q]] if q in mapping else -1)


def compile_prediction(rules, indices):
    rows = rules[list(indices)].tolist()
    return {(i,x):(tuple(rows[x][i]),()) for i,x in EDGES}


def probe(strategy, ask, seed, sig, initial, budgets):
    rules,_ = catalog(sig)
    valid = consistent(sig,initial)
    programs,mass = candidates(sig,valid)
    options = [(s,e,j) for s,e in EDGES for j in range(3)
               if j not in initial.get((s,e),{})]
    Random(seed ^ 0x51A7).shuffle(options)
    if strategy == "refit":
        _,log = query("matched",ask,seed,sig,initial,budgets)
        order,ledger = log["order"],log["labels"]
    else:
        order,ledger = [],[]
    snapshots = {}
    for cost in range(1, 2*max(budgets)+1):
        if strategy == "refit":
            s,e,j = order[cost-1]
            y = ledger[cost-1][1]
        else:
            if strategy == "random":
                item = options[0]
            elif len(programs)>1:
                item = pick(rules,programs,mass,options,cost%2==1,strategy)
            else:
                # Test assumptions against the full V4 catalog when the
                # compact version space is exhausted or already unanimous.
                scores = [infer(sig,tuple(np.flatnonzero(row)),"matched") for row in valid]
                item = max(options,key=lambda q:scores[q[1]][q[0],q[2]])
            options.remove(item)
            order.append(list(item))
            s,e,j = item
            y = ask(probe_word((s,e),j),ledger)
        valid[e] &= rules[:,s,j] == y
        if not valid[e].any():
            raise ValueError("inconsistent observation")
        if len(programs):
            keep = rules[programs[:,e],s,j] == y
            programs,mass = programs[keep],mass[keep]
        if cost%2 == 0 and cost//2 in budgets:
            winners = valid.argmax(1) if not len(programs) or strategy == "steer" else programs[mass.argmax()]
            snapshots[cost//2] = compile_prediction(rules,winners)
    return snapshots, {"order":order,"labels":ledger}


def fit(answer,seed,budgets,panel="standard",arms=None):
    if panel not in ("standard","lean"):
        raise ValueError("unknown panel")
    allowed = STANDARD if panel=="standard" else LEAN
    if arms is None:
        arms = allowed
    if not budgets or min(budgets)<1 or max(budgets)>54 or not arms or not set(arms)<=set(allowed):
        raise ValueError("invalid replay design")
    def ask(word,ledger):
        y = answer(word)
        if y not in (1,2,3):
            raise ValueError("invalid response")
        ledger.append([list(word),y])
        return y
    common = []
    labels = [[ask(p+q,common) for q in (*PROBES,(11,))] for p in ACCESS]
    sig = tuple(tuple(row[:3]) for row in labels)
    actions = [(a,b,x) for a,b,_,x in labels]
    base,pool,screen = plan(seed)
    seen = {edge:dict(enumerate(sig[t])) for edge,t in TREE.items()}
    for edge in base:
        seen[edge] = {j:ask(probe_word(edge,j),common) for j in range(3)}
    if panel=="standard":
        for edge in pool:
            j = screen[edge]
            seen[edge] = {j:ask(probe_word(edge,j),common)}
    results = {b:{} for b in budgets}
    receipt = {"common":common,"arms":{}}
    for arm in arms:
        if arm in ("matched","previous"):
            method = "targeted" if arm=="previous" else arm
            models,log = query(method,ask,seed,sig,seen,budgets)
        elif arm=="predictive":
            models,log = legacy(arm,ask,sig,seen,pool,screen,set(),budgets)
        elif arm=="weighted":
            models,log = acquire(arm,ask,seed,sig,seen,budgets)
        else:
            models,log = probe(arm,ask,seed,sig,seen,budgets)
        for b in budgets:
            results[b][arm] = compile_rows(sig,actions,models[b])
        receipt["arms"][arm] = log
    return results,receipt
