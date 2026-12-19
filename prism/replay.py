"""Offline planning on shared menus. The learner never sees the device key."""
from functools import lru_cache
from random import Random

import numpy as np

from challenge.learn import ACCESS, EDGES, PROBES, compile_rows, probe_word
from focus.replay import infer
from horizon.replay import library, schedule as prior_schedule
from pinpoint.replay import compile_prediction, consistent

ARMS = ("targeted", "peak", "entropy", "myopic", "random")
COMMON = dict(scan=76, fixture=76, open=76, burst=81, static=76, shuffled=81, cold=72)
PORTS = (4,5,6,8)


def schedule(seed, panel):
    if panel not in COMMON:
        raise ValueError("unknown panel")
    if panel in ("burst","shuffled"):
        return prior_schedule(seed,"shuffled")
    tree, shared = prior_schedule(seed,"cold")
    if panel == "fixture":
        shared = [(15,e,0) for e in PORTS]
    elif panel != "cold":
        rng = Random(seed)
        shared = [(rng.choice([15,16]),e,rng.randrange(2)) for e in PORTS]
    return tree,shared


@lru_cache(maxsize=16)
def windows(seed, panel):
    """Public schedule before excluding the buyer's own earlier purchases."""
    tree, shared = schedule(seed,panel)
    deck = [(s,e,j) for s,e in EDGES if (s,e) not in tree
            for j in range(3) if (s,e,j) not in shared]
    Random(seed ^ 0x51A7).shuffle(deck)
    deck = tuple(deck)
    offers = [deck]*16
    if panel in ("scan","fixture","open","burst"):
        for i,port in enumerate(Random(seed+9183).sample(PORTS,4)[:2]):
            if panel != "open":
                offers[2*i] = tuple(q for q in deck if q[0]<9 or q[1]==port or q[2]!=2)
            offers[2*i+1] = tuple(q for q in deck if q[0]>=9 and q[1]==port and q[2]==2)
    return tuple(offers)


def bits(array):
    return int.from_bytes(np.packbits(array,bitorder="little"),"little")


def split(mask, test):
    return tuple(x & mask for x in test if x & mask)


class Space:
    """V5 compatibility and first-maximum prediction, indexed for repeated splits."""
    def __init__(self,sig):
        self.rules,self.programs,mass = library(sig,False)[:3]
        self.full = (1<<len(mass))-1
        self.tiers = [(int(w),bits(mass==w)) for w in np.unique(mass)[::-1]]
        self.votes = {}
        for s,e in EDGES:
            for j in range(3):
                column = self.rules[self.programs[:,e],s,j]
                self.votes[s,e,j] = tuple(bits(column==y) for y in (1,2,3))
        self.codes = {q:tuple(sorted(b for b in votes if b))
                      for q,votes in self.votes.items()}

    def leading(self,mask):
        for _,tier in self.tiers:
            if mask & tier:
                return mask & tier
        raise ValueError("no consistent device assignment")

    @lru_cache(maxsize=32768)
    def ranking(self,mask,part):
        leaders = self.leading(mask)
        # Fixed parent mass. Minimizing collisions is exactly maximizing Gini.
        modal = -sum((x & leaders).bit_count()**2 for x in part)
        full = -sum(sum(w*(x & tier & mask).bit_count() for w,tier in self.tiers)**2
                    for x in part)
        return modal,full

    @lru_cache(maxsize=1024)
    def compile(self,idx,sig,actions):
        return compile_rows(sig,actions,compile_prediction(self.rules,self.programs[idx]))


@lru_cache(maxsize=4)
def space(sig):
    return Space(sig)


class Plan:
    """Constrained four-answer tree over initially leading hypotheses.

    A leaf either keeps the simulated greedy deployment or recovers the
    hypothesis exactly. Only its first surviving leader can be exact.
    Future windows are known, responses are not.
    """
    def __init__(self,world,menus,start,begin=0,protect=True):
        self.end = 4 if protect else begin+2
        self.allowed = {1:{},3:{}} if protect else {}
        self.memo = {}
        root = world.leading(start)
        self.tests = {}
        for k in range(begin,self.end):
            self.tests[k] = tuple(dict.fromkeys(split(root,p) for p in menus[k]))

        def greedy(mask,k):
            leaders = root & mask
            part = max(menus[k],key=lambda p:world.ranking(mask,p))
            for child in split(mask,part):
                current = leaders & child
                if not current:
                    continue
                if k in self.allowed:
                    first = current & -current
                    self.allowed[k][first] = current
                if k+1 < self.end:
                    greedy(child,k+1)
        if protect:
            greedy(start,begin)

    def choices(self,mask,k):
        key = mask,k
        if key in self.memo:
            return self.memo[key]
        choices = {}
        for part in self.tests[k]:
            gain = [0,0]
            for child in split(mask,part):
                first = child & -child
                if k in self.allowed and (child ^ first) & ~self.allowed[k].get(first,0):
                    break
                if k%2:
                    gain[k//2] += 1
                if k+1 < self.end:
                    future = self.choices(child,k+1)
                    if not future:
                        break
                    a,b = max(future.values())
                    gain[0] += a
                    gain[1] += b
            else:
                choices[part] = tuple(gain)
        self.memo[key] = choices
        return choices


def choose(arm,world,ids,menu,plan,k,root):
    if arm == "entropy":
        return max(menu,key=lambda p:world.ranking(ids,p)[1])
    if plan is None:
        return max(menu,key=lambda p:world.ranking(ids,p))
    leaders = world.leading(ids)
    scores = plan.choices(leaders,k)
    if not scores:
        raise ValueError("infeasible continuation")
    return max(menu,key=lambda p:(scores.get(split(root,p),(-1,-1)),world.ranking(ids,p)))


def fit(anchor,device,seed,budgets,panel,arms=ARMS):
    if (not budgets or min(budgets)<1 or max(budgets)>8 or not arms or
            len(set(arms))!=len(arms) or not set(arms)<=set(ARMS)):
        raise ValueError("invalid experiment")
    tree,initial = schedule(seed,panel)
    log = {"common":[],"arms":{}}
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
    results = {b:{} for b in budgets}
    for arm in arms:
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
                scores = [infer(sig,tuple(np.flatnonzero(r)),"matched") for r in valid_rows]
                item = max(available(),key=lambda q:scores[q[1]][q[0],q[2]])
            else:
                leaders = world.leading(ids)
                if k>=4 or not leaders & root:
                    plan = None
                elif arm=="targeted" and k==0:
                    plan = Plan(world,menus,start)
                elif arm=="myopic" and k%2==0:
                    root = leaders
                    plan = Plan(world,menus,ids,k,False)
                part = choose(arm,world,ids,menus[k],plan,k,root)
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
