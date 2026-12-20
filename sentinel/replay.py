"""Deploy the same first surviving leader after four adaptively chosen tests.

All acquisition uses the V10 driver contract, including the tie order and
fallback. The two new schedules complete the three-by-two connector grid.
No assignment, other transcript or evaluation job is available to a planner.
"""
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
from random import Random

import numpy as np

from balance import replay as v10
from balance.replay import (Local, Guarded, Plan, PORTS, choose, consistent, fallback,
                            promises, roles, space, split, tests)
from challenge.learn import ACCESS, PROBES, probe_word

# "targeted" anticipates two inspections, "standard" anticipates none.
# "mean" uses the inspected forecast without population level risk constraints.
LEARNED = ("targeted","standard","mean")
PLANNED = (*LEARNED,"balanced","local","guarded")
ARMS = ("targeted","guarded","balanced","standard","mean","local","myopic",
        "peak","entropy","random")
EXTRA = {"eclipse":"ring","outage":"paired"}
SCHEDULED = {**v10.SCHEDULED,**EXTRA}
STRUCTURED = (*v10.STRUCTURED,*EXTRA)
COMMON = {**v10.COMMON,**dict.fromkeys(EXTRA,72)}
ORDERS = tuple(permutations(PORTS))
POLICY = Path(__file__).resolve().parents[1]/"configs/sentinel-policy.json"
SCALE = 1000000


def layout(seed,panel):
    return v10.layout(seed,EXTRA.get(panel,panel))


def layouts(panel,order):
    return v10.layouts(EXTRA.get(panel,panel),order)


def schedule(seed,panel):
    return v10.schedule(seed,EXTRA.get(panel,panel))


def windows(seed,panel):
    return v10.windows(seed,"blackout" if panel in EXTRA else panel)


def contexts(world,sig,menus,local):
    """Simulate both policies independently of any actual purchased answer."""
    return _simulate(world,sig,tuple(tuple(m) for m in menus[:4]),local.options,local.support)


@lru_cache(64)
def _simulate(world,sig,menus,options,support):
    # Only ordered public vote partitions matter in the two shadow policies.
    guard = Guarded(world,sig,menus,Local(options,support))
    guard.support = support
    return options,guard.targets,promises(world,menus,guard)


@lru_cache(4)
def relative(world,sig):
    legend = roles(world,sig)
    return {(t,d):ORDERS.index(tuple(v[u.index(e)] for e in PORTS))
            for u,t in legend.items() for v,d in legend.items()}


@lru_cache(4096)
def choices(world,sig,context):
    """Identify a public decision problem by its reachable deployment maps."""
    options,local,guard = context
    feasible = sorted(v10.candidates(world.leading(world.full),options,guard))
    if guard not in feasible:
        raise ValueError("Guarded plan missing")
    canon = relative(world,sig)
    def encode(rows):
        return tuple((canon[t,a],canon[t,b]) for t,a,b in rows)
    # Sort by outcomes in true-port coordinates. Congruent public problems
    # share a policy even if their questions have different physical names.
    rows = tuple(sorted(map(encode,feasible)))
    key = (encode(local),encode(guard),rows)
    tag = sha256(json.dumps(key,separators=(",",":")).encode()).hexdigest()
    return tag,key,tuple(sorted(feasible,key=encode))


@lru_cache(1)
def policy():
    return json.loads(POLICY.read_bytes())


def select(seed,panel,method,tag,scenario):
    """Choose from a precommitted mixture, independently of device assignment."""
    name = "ring" if panel=="stress" else panel
    entries = policy()["policies"].get(name,{}).get(tag)
    if not entries:
        return scenario[2].index(scenario[1])
    if method=="mean":
        return entries["mean"]
    options = entries[method]
    if sum(w for i,w in options)!=SCALE or any(w<=0 for i,w in options):
        raise ValueError("invalid policy mixture")
    roll = Random(f"sentinel/policy/1/{name}/{seed}").randrange(SCALE)
    for i,weight in options:
        if roll<weight:
            return i
        roll -= weight
    raise ValueError("incomplete policy mixture")


class Targeted:
    def __init__(self,world,sig,menus,local,seed,panel,method):
        self.options = local.options
        context = contexts(world,sig,menus,local)
        tag,key,paths = choices(world,sig,context)
        self.targets = paths[select(seed,panel,method,tag,key)]

    def choices(self,mask,k):
        active = tuple(r for r in self.targets if r[0] & mask)
        return v10.realize(mask,self.options[k:],active)


def fit(anchor,device,seed,budgets,panel,arms=ARMS):
    if (not budgets or min(budgets)<1 or max(budgets)>8 or not arms or
            len(set(arms))!=len(arms) or not set(arms)<=set(ARMS)):
        raise ValueError("invalid experiment")
    tree,initial = schedule(seed,panel)
    order_info = layout(seed,panel)
    log = {"common":[],"arms":{},"layout":order_info}
    def ask(word,ledger,coord=None):
        y = anchor(word) if coord is None else device(coord)
        if y not in (1,2,3):
            raise ValueError("invalid terminal answer")
        ledger.append([list(word),y])
        return y
    common = log["common"]
    labels = [[ask(p+q,common) for q in (*PROBES,(11,))] for p in ACCESS]
    sig = tuple(tuple(row[:3]) for row in labels)
    actions = tuple((a,b,x) for a,b,_,x in labels)
    observations = {edge:dict(enumerate(sig[t])) for edge,t in tree.items()}
    world = space(sig)
    start = world.full
    for s,e,j in initial:
        y = ask(probe_word((s,e),j),common,(s,e,j))
        observations.setdefault((s,e),{})[j] = y
        start &= world.votes[s,e,j][y-1]
    valid = consistent(sig,observations)
    world.leading(start)
    support = 0
    if order_info:
        legend = roles(world,sig)
        support = sum(legend[row] for row in layouts(panel,order_info))
    offers = windows(seed,panel)
    by_window = {}
    # Repeated tests are constant on every surviving program. Each window
    # has duplicate constant alternatives when that partition is needed.
    menus = []
    for window in offers:
        if id(window) not in by_window:
            options = {}
            for q in window:
                options.setdefault(world.codes[q],q)
            by_window[id(window)] = options
        menus.append(by_window[id(window)])
    local = Local(tuple(tests(world,frozenset(menu)) for menu in menus[:4]),support)
    ranks,indices = {},{}
    def singleton(valid_rows,window,used):
        token = tuple(r.tobytes() for r in valid_rows),id(window)
        if token not in ranks:
            values = fallback(sig,token[0])
            if id(window) not in indices:
                indices[id(window)] = np.fromiter((e*54+s*3+j for s,e,j in window),np.intp)
            scores = values[indices[id(window)]]
            # At most 15 unavailable questions precede the next purchase.
            ranks[token] = tuple(window[i] for i in np.argsort(-scores,kind="stable")[:16])
        return next(q for q in ranks[token] if q not in used)

    results = {b:{} for b in budgets}
    for arm in arms:
        method = "myopic" if not support and arm in PLANNED else arm
        valid_rows = valid.copy()
        ids,used = start,set()
        order,ledger,remaining = [],[],[ids.bit_count()]
        plan = None
        root = world.leading(start)
        for k in range(2*max(budgets)):
            def available():
                return (q for q in offers[k] if q not in used)
            if arm=="random":
                item = next(available())
            elif ids.bit_count()==1:
                item = singleton(valid_rows,offers[k],used)
            else:
                leaders = world.leading(ids)
                if k>=4 or not leaders & root:
                    plan = None
                elif method in PLANNED:
                    if not leaders & support:
                        plan = None
                    elif method in LEARNED and k==0:
                        plan = Targeted(world,sig,menus,local,seed,panel,method)
                    elif method=="balanced" and k==0:
                        plan = v10.Targeted(world,sig,actions,menus,local)
                    elif method=="guarded" and k==0:
                        plan = Guarded(world,sig,menus,local)
                    elif method=="local" and k%2==0:
                        plan = local
                elif method=="myopic" and k%2==0:
                    root = leaders
                    plan = Plan(world,menus,ids,k,False)
                part = choose(method,world,ids,menus[k],plan,k,root)
                item = menus[k][part]
                if item in used:
                    item = next(q for q in available() if len(split(ids,world.codes[q]))==1)
            used.add(item)
            order.append(list(item))
            s,e,j = item
            y = ask(probe_word((s,e),j),ledger,item)
            valid_rows[e] &= world.rules[:,s,j]==y
            ids &= world.votes[item][y-1]
            leaders = world.leading(ids)
            remaining.append(ids.bit_count())
            cost = k+1
            if cost%2==0 and cost//2 in budgets:
                idx = (leaders & -leaders).bit_length()-1
                results[cost//2][arm] = world.compile(idx,sig,actions)
        log["arms"][arm] = dict(order=order,labels=ledger,remaining=remaining)
    return results,log
