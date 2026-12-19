"""Counterfactual exact recoveries for V8. No access to run data or truth labels."""
from collections import Counter
from functools import cache
from itertools import permutations, product
import json

from tools.audit_apex import KEYS, Predictor, check, flags, layout, possibilities, read, ROOT, split


def envelope(p):
    """Relax ties to allow a different optimal order at every node."""
    indices = tuple(range(len(p.parts)))
    # Confirm that the complete menu realizes every predictor partition.
    check(p.protections(8001), "empty Cold menu")

    @cache
    def walk(mask, step, support):
        if not support:
            return {()}
        top = mask & p.top
        if step==4:
            return {tuple((x,top & -top) for x in flags(support))}
        scores = p.one(top,top,indices if step%2==0 else ())
        peak = p.collisions(mask)["peak"][0]
        ranks = [(-v,c) for v,c in zip(scores,peak)]
        best = min(ranks)
        options = set()
        for j,rank in enumerate(ranks):
            if rank!=best:
                continue
            children = [walk(g,step+1,support & g) for g in split(mask,p.parts[j]) if support & g]
            for joint in product(*children):
                rows = [r for branch in joint for r in branch]
                if step==2:
                    rows = [(x,top & -top,y) for x,y in rows]
                options.add(tuple(sorted(rows)))
        return options
    return walk


def survey(seeds):
    p = Predictor()
    walk = envelope(p)
    rows = {}
    by_menu = [p.protections(seed) for seed in seeds]
    for panel in ("ring","tile","paired"):
        def drawing(order):
            return sum(p.wirings[key] for key in possibilities(panel,order))
        drawings = Counter(drawing(order) for order in permutations(KEYS))
        check(len(drawings)==6 and set(drawings.values())=={4},"wrong layout orbits")
        check(sum(drawings)==p.top and all(m.bit_count()==4 for m in drawings),"lost assignments")
        solved = {}
        free = {}
        for support in drawings:
            # A separate recursion computes the unconstrained upper bound.
            free[support] = optimum(p,support)
            for promises in walk(p.all,0,support):
                protected = divmod(max(p.protected(p.top,0,promises)),5)
                myopic = tuple(sum(r[0]==r[j] for r in promises) for j in (1,2))
                check(all(a>=b for a,b in zip(protected,myopic)),"protected recovery lost")
                check(free[support]>=protected,"invalid upper bound")
                solved[promises] = (*myopic,*protected,*free[support])
        values = []
        for seed,promises in zip(seeds,by_menu,strict=True):
            support = drawing(layout(seed,panel))
            key = tuple(promises[x] for x in flags(support))
            values.append(solved[key])
        totals = list(map(sum,zip(*values)))
        rows[panel] = dict(distinct_drawings=len(drawings), distinct_promises=len(solved),
                           protected_range=[[min(x),max(x)] for x in list(zip(*solved.values()))[2:4]],
                           relaxed_counts=hist(solved.values()), menu_counts=hist(values),
                           myopic=totals[:2],protected=totals[2:4],unprotected=totals[4:])
        p.protected.cache_clear()
    return dict(menu_seeds=len(seeds),opportunities=4*len(seeds),panels=rows)


def hist(rows):
    return [{"recoveries":list(key),"count":n} for key,n in sorted(Counter(rows).items())]


def optimum(p,support):
    """Two checkpoints, unrestricted four-answer trees, real first-survivor tie order."""
    @cache
    def solve(mask,step):
        if not mask & support:
            return 0
        here = (5 if step==2 else 1 if step==4 else 0)*int(bool(mask & -mask & support))
        if step==4:
            return here
        return here+max(sum(solve(x,step+1) for x in groups)
                        for groups in set(p.outcomes(mask)))
    return divmod(solve(p.top,0),5)


if __name__=="__main__":
    print(json.dumps(survey(read(ROOT/"configs/apex-v8.json")["seeds"]),indent=2))
