"""Exact recovery limits on every V9 drawing. No archive or training data needed."""
from collections import Counter
from functools import lru_cache
from itertools import permutations, product
import json

from tools.audit_delta import Predictor, STRUCTURED, possibilities, schedule, split, v8


def attainable(top, support, menus):
    """Enumerate all joint exact counts after two and four paid answers."""
    @lru_cache(None)
    def solve(leaders, k):
        possible = set()
        for groups in {split(leaders,q) for q in menus[k]}:
            totals = {(0,0)}
            for mask in groups:
                if not mask & support:
                    continue
                hit = int(bool(mask & -mask & support))
                future = {(0,hit)} if k==3 else solve(mask,k+1)
                credit = hit if k==1 else 0
                totals = {(a+c+credit,b+d) for (a,b),(c,d) in product(totals,future)}
            possible.update(totals)
        return possible
    return sorted(solve(top,0))


def study():
    pred = Predictor()
    results = {}
    for panel in STRUCTURED:
        if panel=="stress":
            continue
        # The order within a slot has no effect on attainable counts.
        # Get the public eligibility sets from a non-campaign menu seed.
        _,shared,slots = schedule(-9127,panel)
        assert not shared
        windows = [sorted(qs) for qs in slots[:4]]
        menus = [pred.menu(qs) for qs in windows]
        cuts = []
        for window in windows:
            groups = [split(pred.top,pred.votes[q]) for q in window]
            # Repeating an earlier reading is constant within its branch.
            # A fresh, unused constant reading is always an equivalent choice.
            assert groups.count((pred.top,)) >= 4
            cuts.append(set(groups))
        records = []
        hist = Counter()
        for order in permutations(v8.KEYS):
            support = sum(pred.wirings[t] for t in possibilities(panel,order))
            counts = attainable(pred.top,support,cuts)
            ceiling = max(counts)
            local = pred.deployments(-9127,support,menus,windows)
            policy = pred.deployments(-9127,support,menus,windows,local)
            def totals(mapping):
                return tuple(sum(t==row[k] for t,row in mapping.items()) for k in (1,2))
            x,y = totals(local),totals(policy)
            if not (x in counts and y in counts and x[0]==y[0]==ceiling[0] and x[1]<=y[1]):
                raise ValueError("unattainable or suboptimal first checkpoint")
            hist[ceiling] += 1
            records.append(dict(order=order,attainable=counts,lexicographic_max=ceiling,
                                max_second=max(b for a,b in counts),
                                local_sorted=x,targeted_sorted=y))
        results[panel] = dict(orders=len(records),mounts=4*len(records),
                              eligible=list(map(len,windows)),partitions=list(map(len,cuts)),
                              maxima=[dict(first=a,second=b,orders=n) for (a,b),n in sorted(hist.items())],
                              details=records)
    return results


if __name__=="__main__":
    print(json.dumps(study(),indent=2))
