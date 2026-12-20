"""Exact recovery limits on every V10 drawing. Only public practice inputs are required."""
from collections import Counter
from itertools import permutations
import json
from tools.delta_bounds import attainable

from tools.audit_balance import Predictor, STRUCTURED, possibilities, schedule, split, v8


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
            guarded = pred.deployments(-9127,support,menus,windows,local)
            policy = pred.balanced(-9127,support,menus,windows,local)
            if any(local[t][k]==t and policy[t][k]!=t for t in policy for k in (1,2)):
                raise ValueError("exact Local recovery lost")
            def totals(mapping):
                return tuple(sum(t==row[k] for t,row in mapping.items()) for k in (1,2))
            x,y = totals(local),totals(policy)
            if not (x in counts and y in counts and x[0]==y[0]==ceiling[0] and x[1]<=y[1]):
                raise ValueError("unattainable or suboptimal first checkpoint")
            hist[ceiling] += 1
            records.append(dict(order=order,attainable=counts,lexicographic_max=ceiling,
                                max_second=max(b for a,b in counts),
                                local_sorted=x,targeted_sorted=y,guarded_sorted=totals(guarded)))
        results[panel] = dict(orders=len(records),mounts=4*len(records),
                              eligible=list(map(len,windows)),partitions=list(map(len,cuts)),
                              maxima=[dict(first=a,second=b,orders=n) for (a,b),n in sorted(hist.items())],
                              details=records)
    return results


if __name__=="__main__":
    print(json.dumps(study(),indent=2))
