"""Plan joint two-replay deployments by comparing hypothetical controllers.

The only observations available here are the anchor answers, the public
drawing and timetable, and answers to this policy's own purchases.
"""
from functools import lru_cache
from itertools import product

import numpy as np

from apex.replay import PORTS, fallback, roles
from challenge.learn import ACCESS, PROBES, probe_word
from delta.replay import (COMMON, SCHEDULED, STRUCTURED, Local, Targeted as Guarded,
                          branches, layout, layouts, promises, schedule, tests, windows)
from pinpoint.replay import consistent
from prism.replay import Plan, choose, space, split
from . import practice

ARMS = ("targeted","local","myopic","peak","entropy","random","guarded")


@lru_cache(4)
def rehearsal(world,sig,actions):
    """Canonicalize each hypothetical truth to measure relative, not absolute, errors."""
    legend = roles(world,sig)
    tables = {key:world.compile(bit.bit_length()-1,sig,actions) for key,bit in legend.items()}
    pairs = practice.practice(tables[PORTS])
    profile = practice.agreement(tables,PORTS,pairs)
    results = {}
    for true,t in legend.items():
        for deployed,d in legend.items():
            relative = tuple(deployed[true.index(e)] for e in PORTS)
            results[t,d] = profile[relative]
    receipt = dict(sha256=practice.fingerprint(pairs),banks=list(practice.BANKS),
                   pairs=len(pairs),distinct=len({w for pair in pairs for w in pair}),
                   agreements={",".join(map(str,key)):list(profile[key]) for key in sorted(profile)})
    return results,receipt


@lru_cache(65536)
def candidates(mask,options,rows):
    """Enumerate distinct *joint* deployment maps for adaptive four-answer trees.

    A candidate specifies the first surviving leader at each checkpoint for
    every supported truth. Descendants are independent after a split, but
    choosing the first question must keep all of them jointly realizable.
    """
    k = 4-len(options)
    paths = set()
    for groups,_ in branches(options[0],mask):
        sets = []
        for group in groups:
            active = tuple(r for r in rows if group & r[0])
            if not active:
                continue
            if k%2:
                first = group & -group
                if any(r[0]==r[1+k//2] and r[0]!=first for r in active):
                    break
                if k==3:
                    sets.append((tuple((r[0],first) for r in active),))
                    continue
            future = candidates(group,options[1:],active)
            if not future:
                break
            if k==1:
                future = [tuple((t,first,f) for t,f in choice) for choice in future]
            sets.append(future)
        else:
            for path in product(*sets):
                paths.add(tuple(sorted(z for sub in path for z in sub)))
    return frozenset(paths)


def utility(path,base,profile):
    """Prefer broad first-replay improvements with a conservative second replay."""
    banks = [0]*len(practice.BANKS)
    wins = losses = exact = later = changed = 0
    for (t,a,b),(u,x,y) in zip(path,base,strict=True):
        if t!=u or (x==t and a!=t) or (y==t and b!=t):
            return None
        if b!=y:
            delta = sum(profile[t,b])-sum(profile[t,y])
            if delta<=len(banks)*practice.SIZE//64:
                return None
            later += delta
            changed += 1
        exact += int(b==t)
        if a!=x:
            first = 0
            for j,(new,old) in enumerate(zip(profile[t,a],profile[t,x],strict=True)):
                banks[j] += new-old
                first += new-old
            wins += int(first>0)
            losses += int(first<0)
            changed += 1
    net = sum(banks)
    if net<0 or wins<2*losses:
        return None
    return (net+len(banks)*min(banks),net,exact,later,-changed)


@lru_cache(8192)
def best(world,sig,actions,options,base):
    profile = rehearsal(world,sig,actions)[0]
    feasible = candidates(world.leading(world.full),options,base)
    if base not in feasible:
        raise ValueError("missing Local plan")
    # Equal objectives prefer the lexicographically earliest deployment map.
    return max(sorted(feasible),key=lambda path:utility(path,base,profile) or (-1,))


@lru_cache(65536)
def realize(mask,options,rows):
    """Keep only tests that can still reach the committed map on every branch."""
    k = 4-len(options)
    values = {}
    for groups,aliases in branches(options[0],mask):
        for group in groups:
            active = tuple(r for r in rows if group & r[0])
            if not active:
                continue
            if k%2 and any(r[1+k//2] != group & -group for r in active):
                break
            if k<3 and not realize(group,options[1:],active):
                break
        else:
            values.update(dict.fromkeys(aliases,(0,0)))
    return values


class Targeted:
    def __init__(self,world,sig,actions,menus,local):
        self.options = local.options
        self.base = promises(world,menus,local)
        self.targets = best(world,sig,actions,self.options,self.base)

    def choices(self,mask,k):
        return realize(mask,self.options[k:],tuple(r for r in self.targets if r[0] & mask))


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
    ranks = {}
    def singleton(valid_rows,window,used):
        token = tuple(r.tobytes() for r in valid_rows),id(window)
        if token not in ranks:
            values = fallback(sig,token[0])
            scores = values[np.fromiter((e*54+s*3+j for s,e,j in window),np.intp)]
            # At most 15 unavailable questions precede the next purchase.
            ranks[token] = tuple(window[i] for i in np.argsort(-scores,kind="stable")[:16])
        return next(q for q in ranks[token] if q not in used)

    results = {b:{} for b in budgets}
    for arm in arms:
        method = "myopic" if not support and arm in ("targeted","local","guarded") else arm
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
                elif method in ("targeted","local","guarded"):
                    if not leaders & support:
                        plan = None
                    elif method=="targeted" and k==0:
                        plan = Targeted(world,sig,actions,menus,local)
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
