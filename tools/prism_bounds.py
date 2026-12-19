"""Counterfactual exact identification over all 24 devices per V7 menu seed.

Diagnostic only. No campaign labels, learned policy, tables or held-out cases.
"""
import json
from collections import Counter
from functools import lru_cache

from .audit_prism import Predictor, ROOT, PANELS, check, read, schedule
from .horizon_ceiling import split, verify_leaders


def leaves(p, top, mask, menus):
    """All Peak terminal groups, conditional on a common screen transcript."""
    layer, stages = [mask], []
    for k, menu in enumerate(menus):
        children = []
        for group in layer:
            if (group & top).bit_count()==1:
                children.append(group)
                continue
            scores = p.collisions(group)["peak"][0]
            best = min(menu,key=scores.__getitem__)
            children.extend(b for b in split(group,p.parts[best]) if b & top)
        layer = children
        if k%2:
            stages.append(tuple(sorted(g & top for g in layer)))
    return stages


def eligible(mask,groups):
    """Unrestricted, exact singleton, or subset preserving the same first leader."""
    return (not groups or mask.bit_count()==1 or
            any(mask & ~g == 0 and g & -g == mask & -mask for g in groups))


@lru_cache(maxsize=16384)
def branches(mask,window):
    return tuple(set(split(mask,p) for p in window))


@lru_cache(maxsize=32768)
def maximum(mask,windows,protection):
    """Optimize lexicographically over the next one or two replay units."""
    if mask.bit_count()==1:
        return 1,1
    values = []
    first,second = windows[:2]
    for groups in branches(mask,first):
        total = [0,0]
        for group in groups:
            options = []
            for leaves2 in branches(group,second):
                if all(eligible(leaf,protection[0]) for leaf in leaves2):
                    if len(windows)==2:
                        options.append((len(leaves2),0))
                    else:
                        future = [maximum(x,windows[2:],protection[1:]) for x in leaves2]
                        if all(future):
                            options.append((len(leaves2),sum(f[0] for f in future)))
            if not options:
                break
            x,y = max(options)
            total[0] += x
            total[1] += y
        else:
            values.append(tuple(total))
    return max(values,default=None)


class Survey:
    def __init__(self):
        self.p = Predictor()
        self.top = self.p.weights[max(self.p.weights)]
        self.cuts = tuple(split(self.top,part) for part in self.p.parts)
        self.menus = {}

    def examine(self,seed,panel):
        p,top = self.p,self.top
        _,shared,windows = schedule(seed,panel)
        # Condition on observed answers, preserving all lower-tier rows for
        # Peak's secondary score. One question can never mix distinct screens.
        layer = [p.all]
        for q in shared:
            layer = [child for g in layer for child in split(g,p.votes[q]) if child & top]
        check(sum(x & top for x in layer)==top,"lost a binding")
        order,menus = [],[]
        seen = {}
        for win in windows[:4]:
            if id(win) not in seen:
                ids = [p.index[q] for q in win]
                counts = Counter(self.cuts[i] for i in ids)
                # Three earlier purchases cannot exhaust a nonempty cut.
                check(min(counts.values())>=4,"check repeat availability")
                key = tuple(sorted(counts))
                seen[id(win)] = (tuple(dict.fromkeys(ids)),self.menus.setdefault(key,key))
            i,w = seen[id(win)]
            order.append(i)
            menus.append(w)
        sums = [0]*6
        for mask in layer:
            a,b = leaves(p,top,mask,order)
            safe = maximum(mask & top,tuple(menus),(a,b))
            free = maximum(mask & top,tuple(menus),((),()))
            check(safe and safe[0]>=len(a) and safe[1]>=len(b) and free>=safe,
                  "inconsistent recovery limits")
            for j,n in enumerate((len(a),len(b),*safe,*free)):
                sums[j] += n
        return sums


def survey(seeds):
    experiment = Survey()
    verify_leaders(experiment.p,experiment.top)
    results = {}
    for panel in PANELS:
        rows = [experiment.examine(seed,panel) for seed in seeds]
        totals = list(map(sum,zip(*rows)))
        results[panel] = dict(peak=totals[:2],optimal_safe=totals[2:4],
                              optimal_unprotected=totals[4:],
                              more_safe=[sum(r[j+2]>r[j] for r in rows) for j in range(2)],
                              distributions=[dict(sorted(Counter(r[j] for r in rows).items()))
                                             for j in range(6)])
    return dict(menu_seeds=len(seeds),devices_per_menu=24,
                opportunities_per_panel=24*len(seeds),results=results)


if __name__ == "__main__":
    print(json.dumps(survey(read(ROOT/"configs/prism-v7.json")["seeds"]),indent=2))
