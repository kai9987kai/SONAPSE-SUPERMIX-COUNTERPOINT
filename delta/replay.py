"""Choose probes with the fixed V5 predictor on the V8 connector diagrams."""
from functools import lru_cache

import numpy as np

from apex import replay as v8
from apex.replay import PORTS, fallback, roles
from challenge.learn import ACCESS, PROBES, probe_word
from pinpoint.replay import consistent
from prism.replay import Plan, choose, space, split

ARMS = ("targeted","local","myopic","peak","entropy","random")
SCHEDULED = dict(pulse="tile", blackout="tile", duplex="paired", rotary="ring")
STRUCTURED = (*SCHEDULED, *v8.STRUCTURED)
COMMON = {**dict.fromkeys(SCHEDULED,72), **v8.COMMON}


def layout(seed,panel):
    return v8.layout(seed,SCHEDULED.get(panel,panel))


def layouts(panel,order):
    return v8.layouts(SCHEDULED.get(panel,panel),order)


def schedule(seed,panel):
    return v8.schedule(seed,SCHEDULED.get(panel,panel))


@lru_cache(32)
def windows(seed,panel):
    base = v8.windows(seed,SCHEDULED.get(panel,panel))
    if panel not in SCHEDULED:
        return base
    slots = list(base)
    if panel=="blackout":
        slots[2] = slots[3] = tuple(q for q in base[0] if q[2]!=2)
    else:
        slots[1] = slots[3] = tuple(q for q in base[0] if q[0]>=9 and q[2]==2)
    return tuple(slots)


def bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


@lru_cache(8)
def ranks(world,sig):
    """How much of the guarded-edit mechanism would still be correct?"""
    legend = roles(world,sig)
    result = {}
    for true,t in legend.items():
        arm,swap = true.index(4),true.index(6)
        for deployment,d in legend.items():
            if d==t:
                value = 3
            elif deployment[arm]!=4:
                value = 0
            elif deployment[swap]!=6:
                value = 1
            else:
                value = 2
            result[t,d] = value
    return result


@lru_cache(64)
def tests(world,menu):
    top = world.leading(world.full)
    return tuple(sorted({split(top,p) for p in menu}))


@lru_cache(32768)
def branches(options,mask):
    # Group by the partition induced on the current branch. Preserve all
    # full-test aliases so the real selection can still use V8's tie order.
    aliases = {}
    for cut in options:
        groups = tuple(sorted(split(mask,cut)))
        aliases.setdefault(groups,[]).append(cut)
    return tuple(aliases.items())


@lru_cache(65536)
def local_values(mask,support,options,second):
    """V8 Local, now respecting both public menus of a scheduled unit."""
    out = {}
    for groups,aliases in branches(options,mask):
        if second:
            value = sum(max(local_values(g,support & g,second,()).values())[0] for g in groups)
        else:
            value = sum(bool(g & -g & support) for g in groups)
        for cut in aliases:
            out[cut] = (value,0)
    return out


class Local:
    def __init__(self,options,support):
        self.options = options
        self.support = support

    def choices(self,mask,k):
        following = () if k%2 else self.options[k+1]
        return local_values(mask,self.support & mask,self.options[k],following)


def promises(world,menus,plan):
    """Simulate Local's two deployments for each drawing-compatible hypothesis."""
    top = world.leading(world.full)
    records = {bit:[bit] for bit in bits(plan.support)}
    layer = [world.full]
    for k in range(4):
        children = []
        for mask in layer:
            part = choose("local",world,mask,menus[k],plan,k,top)
            for g in split(mask,part):
                supported = g & plan.support
                if supported:
                    children.append(g)
                    if k%2:
                        leaders = g & top
                        for bit in bits(supported):
                            records[bit].append(leaders & -leaders)
        layer = children
    return tuple(map(tuple,records.values()))


@lru_cache(65536)
def improve(world,sig,mask,k,options,targets):
    """At each checkpoint match Local's program or raise its rank for that truth."""
    values = {}
    rating = ranks(world,sig)
    for groups,aliases in branches(options[k],mask):
        now = exact = later = 0
        for g in groups:
            active = tuple(row for row in targets if row[0] & g)
            if not active:
                continue
            if k%2:
                first = g & -g
                valid = True
                for row in active:
                    truth,base = row[0],row[1+k//2]
                    if first!=base:
                        if rating[truth,first]<=rating[truth,base]:
                            valid = False
                            break
                        if k==1:
                            now += 1
                        else:
                            later += 1
                    if k==3:
                        exact += int(first==truth)
                if not valid:
                    break
                if k==3:
                    continue
            future = improve(world,sig,g,k+1,options,active)
            if not future:
                break
            a,b,c = max(future.values())
            now += a
            exact += b
            later += c
        else:
            for cut in aliases:
                values[cut] = now,exact,later
    return values


class Targeted:
    def __init__(self,world,sig,menus,local):
        self.world = world
        self.sig = sig
        self.options = local.options
        self.targets = promises(world,menus,local)

    def choices(self,mask,k):
        return improve(self.world,self.sig,mask,k,self.options,
                       tuple(row for row in self.targets if row[0] & mask))


def fit(anchor,device,seed,budgets,panel,arms=ARMS):
    if (not budgets or min(budgets)<1 or max(budgets)>8 or not arms or
            len(set(arms))!=len(arms) or not set(arms)<=set(ARMS)):
        raise ValueError("invalid experiment")
    if panel not in STRUCTURED:
        return v8.fit(anchor,device,seed,budgets,panel,arms)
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
        method = arm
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
                elif method in ("targeted","local"):
                    if not leaders & support:
                        plan = None
                    elif method=="targeted" and k==0:
                        plan = Targeted(world,sig,menus,local)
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
