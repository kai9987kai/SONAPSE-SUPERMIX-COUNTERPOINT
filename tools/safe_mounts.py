"""Evaluate the exact-or-identical option over a balanced drawing grid.

Use public menus and simulated device answers only. No campaign files or
observed histories enter the comparison.
"""
from collections import defaultdict, Counter
from functools import lru_cache
import json

from challenge.learn import probe_word
from counterpoint.export import encode
from delta import replay
from frontier.campaign import answer as simulator
from horizon.campaign import translate
from targeted_replay import fit_safe
from tools.verify_v2 import product, decode


def grid():
    # First eight public menus in each order stratum, no outcome filtering.
    bins = defaultdict(list)
    seed = 80001
    while sum(map(len,bins.values()))<24*8:
        order = tuple(replay.layout(seed,"tile"))
        if len(bins[order])<8:
            bins[order].append(seed)
        seed += 1
    return sorted(seed for row in bins.values() for seed in row)


@lru_cache(None)
def exact(raw):
    return not product(decode(raw))[1]


def comparison(panel, seeds):
    rows = {b:Counter(local=0,safe=0,identical=0,repairs=0) for b in (1,2)}
    for seed in seeds:
        order = replay.layout(seed,panel)
        menus = replay.windows(seed,panel)
        for mount in replay.layouts(panel,order):
            key = list(range(9))
            for e,role in zip(replay.PORTS,mount):
                key[e] = role
            trace = []
            def anchor(word):
                trace.append(word)
                return simulator(word)
            def device(q):
                s,e,j = q
                return anchor(probe_word((s,key[e]),j))
            args = anchor,device,seed,[1,2],panel
            safe,log = fit_safe(*args,trusted_layout=True)
            paid = list(map(tuple,log["arms"]["targeted"]["order"]))
            if (len(trace)!=76 or len(set(paid))!=len(paid) or len(paid)!=4 or
                    not all(q in window for q,window in zip(paid,menus))):
                raise ValueError("illegal purchases")
            trace.clear()
            local,control = replay.fit(*args,arms=["local"])
            if len(trace)!=76 or log["common"]!=control["common"]:
                raise ValueError("unmatched control")
            for b,c in rows.items():
                a = encode(translate(safe[b]["targeted"],key))
                z = encode(translate(local[b]["local"],key))
                if a!=z and (b==1 or not exact(a) or exact(z)):
                    raise ValueError(f"protection failed on {panel}/{seed}/{mount}/{b}")
                c.update(local=int(exact(z)),safe=int(exact(a)),
                         identical=int(a==z),repairs=int(a!=z))
    return rows


def survey():
    seeds = grid()
    rows = {p:comparison(p,seeds) for p in replay.STRUCTURED if p!="stress"}
    return dict(orders=24,menus_per_order=8,mounts_per_menu=4,devices_per_panel=len(seeds)*4,
                seeds=seeds,exact=rows)


if __name__=="__main__":
    print(json.dumps(survey(),indent=2))
