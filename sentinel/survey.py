"""Summarize public menus and unlabelled practice without querying a device."""
from collections import Counter
from hashlib import sha256

from challenge.learn import ACCESS, PROBES
from . import replay as r, practice

START = 115001
COUNT = 16384
PANELS = (*r.SCHEDULED,"ring","tile","paired")


def setup(anchor):
    labels = bytes(anchor(p+q) for p in ACCESS for q in (*PROBES,(11,)))
    if len(labels)!=72 or not set(labels)<={1,2,3}:
        raise ValueError("invalid setup")
    rows = tuple(zip(*[iter(labels)]*4,strict=True))
    return labels,tuple(row[:3] for row in rows),tuple((a,b,x) for a,b,_,x in rows)


def programs(sig,actions):
    world = r.space(sig)
    legend = r.roles(world,sig)
    return [world.compile(legend[v].bit_length()-1,sig,actions) for v in r.ORDERS]


def problems(sig,seeds,panels=PANELS):
    """Neither the unobservable wiring nor the draw routine is an argument."""
    world = r.space(sig)
    legend = r.roles(world,sig)
    examples = {}
    counts = {p:Counter() for p in panels}
    for seed in seeds:
        # The public order and shuffled deck are shared by all these panels.
        offers = {}
        for panel in panels:
            order = r.layout(seed,panel)
            support = sum(legend[row] for row in r.layouts(panel,order))
            menus = []
            for slot in r.windows(seed,panel)[:4]:
                if slot not in offers:
                    offers[slot] = dict.fromkeys(world.codes[q] for q in slot)
                menus.append(offers[slot])
            opts = tuple(r.tests(world,frozenset(menu)) for menu in menus)
            local = r.Local(opts,support)
            tag,key,_ = r.choices(world,sig,r.contexts(world,sig,menus,local))
            if examples.setdefault(tag,key)!=key:
                raise ValueError("ambiguous context")
            counts[panel][tag] += 1
    return dict(contexts=examples,counts=counts)


def collect(anchor):
    labels,sig,actions = setup(anchor)
    forecast = practice.estimate(programs(sig,actions))
    print(f"Rehearsed {forecast['words']} unlabelled histories",flush=True)
    return dict(anchors=sha256(labels).hexdigest(),practice=forecast,start=START,
                count=COUNT,**problems(sig,range(START,START+COUNT)))
