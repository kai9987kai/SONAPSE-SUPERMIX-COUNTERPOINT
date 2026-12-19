"""V8 question selection. No access to device creation, other transcripts or tests."""
from functools import lru_cache
from random import Random

import numpy as np

from challenge.learn import ACCESS, PROBES, probe_word
from focus.replay import infer
from pinpoint.replay import consistent
from prism import replay as prior
from prism.replay import PORTS, Plan, choose, space, split

ARMS = ("targeted", "myopic", "local", "peak", "entropy", "random")
STRUCTURED = ("ring","tile","paired","stress")
COMMON = {**dict.fromkeys(STRUCTURED,72), **prior.COMMON}


def layout(seed,panel):
    """Public physical port order, generated independently of the mount."""
    return Random(seed+227411).sample(PORTS,4) if panel in STRUCTURED else []


def layouts(panel,order):
    """Possible role sequences in physical port ID order from the drawing alone."""
    if panel not in STRUCTURED or sorted(order)!=list(PORTS):
        raise ValueError("expected a connector drawing")
    if panel in ("ring","stress"):
        rotations = [PORTS[i:]+PORTS[:i] for i in range(4)]
    elif panel == "tile":
        a,b,c,d = PORTS
        rotations = [(a,b,c,d),(b,a,d,c),(c,d,a,b),(d,c,b,a)]
    else:
        rotations = [a+b for a in (PORTS[:2],PORTS[1::-1])
                         for b in (PORTS[2:],PORTS[3:1:-1])]
    return tuple(tuple(row[order.index(e)] for e in PORTS) for row in rotations)


def schedule(seed,panel):
    return prior.schedule(seed,"cold" if panel in STRUCTURED else panel)


def windows(seed,panel):
    return prior.windows(seed,"cold" if panel in STRUCTURED else panel)


@lru_cache(8)
def roles(world,sig):
    """Match grammar primitives to the connector legend using learned anchor signatures."""
    source = np.asarray(sig)
    active = source[:,2] != source[0,2]
    swap = source.copy()
    swap[active,:2] = source[active,1::-1]
    swap[:,2] = source[0,2]
    def write(flag):
        out = source.copy()
        out[:,2] = flag
        return out
    labels = (write(source[active,2][0]), write(source[0,2]), swap, source)
    named = {}
    for e,rule in zip(PORTS,labels):
        idx, = np.flatnonzero((world.rules==rule).all(axis=(1,2)))
        named[idx] = e
    top = world.leading(world.full)
    result = {}
    while top:
        bit = top & -top
        program = world.programs[bit.bit_length()-1]
        result[tuple(named[program[e]] for e in PORTS)] = bit
        top ^= bit
    if len(result)!=24:
        raise ValueError("incompatible connector grammar")
    return result


@lru_cache(16)
def cuts(world):
    top = world.leading(world.full)
    return tuple(dict.fromkeys(split(top,p) for p in world.codes.values()))


@lru_cache(8192)
def branches(world,mask):
    # Structured panels have the complete Cold menu. A previously bought
    # split is constant on the branch. There are duplicate constant options.
    return tuple((p,split(mask,p)) for p in cuts(world))


class Protected:
    """Optimize the deployed first survivor while retaining all off-drawing rivals."""
    def __init__(self,world,menus,start,support,begin=0,protect=True):
        self.world = world
        self.support = support
        self.end = 4 if protect else begin+2
        self.allowed = {1:{},3:{}} if protect else {}
        self.memo = {}
        self.root = world.leading(start)
        if protect:
            self.trace(menus,start,0)

    def trace(self,menus,mask,k,plan=None,root=None):
        """Hypothetical V7 Myopic, simulated only where the drawing permits a truth."""
        if k%2==0:
            root = self.world.leading(mask)
            plan = Plan(self.world,menus,mask,k,False)
        part = choose("myopic",self.world,mask,menus[k],plan,k,root)
        for child in split(mask,part):
            leaders = child & self.root
            supported = leaders & self.support
            if not supported:
                continue
            if k%2:
                self.allowed[k][leaders & -leaders] = supported
            if k+1<self.end:
                self.trace(menus,child,k+1,plan,root)

    def choices(self,mask,k):
        key = mask,k
        if key in self.memo:
            return self.memo[key]
        scores = {}
        for p,groups in branches(self.world,mask):
            gain = [0,0]
            for g in groups:
                possible = g & self.support
                if not possible:
                    continue
                if k%2:
                    first = g & -g
                    if k in self.allowed and possible & ~(first | self.allowed[k].get(first,0)):
                        break
                    gain[k//2] += int(bool(first & possible))
                if k+1 < self.end:
                    later = self.choices(g,k+1)
                    if not later:
                        break
                    a,b = max(later.values())
                    gain[0] += a
                    gain[1] += b
            else:
                scores[p] = tuple(gain)
        self.memo[key] = scores
        return scores


@lru_cache(2048)
def fallback(sig, rows):
    """Start with the same V6 per-coordinate scores, before the seeded tie break."""
    return np.stack([infer(sig,tuple(np.flatnonzero(np.frombuffer(row,dtype=bool))),"matched")
                     for row in rows]).ravel()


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
        method = "myopic" if not support and arm in ("targeted","local") else arm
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
                        plan = Protected(world,menus,start,support)
                    elif method=="local" and k%2==0:
                        # Local starts from the currently surviving leaders.
                        # Index all tests by the full original top tier.
                        plan = Protected(world,menus,ids,support,k,False)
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
