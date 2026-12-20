"""Inspect a V10 public plan without reading any timestamped question log."""
from argparse import ArgumentParser
from functools import lru_cache
import json

from balance.replay import windows
from tools.audit_balance import Predictor, STRUCTURED, layout, possibilities, flags


class Plans:
    def __init__(self):
        self.predictor = Predictor()
        self.index = {bit:i for i,bit in enumerate(flags(self.predictor.top))}

    def plan(self,seed,panel):
        if panel not in STRUCTURED:
            raise ValueError("a public diagram is required")
        p = self.predictor
        order = layout(seed,panel)
        support = sum(p.wirings[key] for key in possibilities(panel,order))
        # Only use the public windows. No mount or paid answer is consulted.
        offers = windows(seed,panel)
        menus = {id(w):p.menu(w) for w in offers[:4]}
        first = [menus[id(w)] for w in offers[:4]]
        local = p.deployments(seed,support,first,offers)
        slots = tuple(tuple(sorted(m)) for m in first)
        return self.details(tuple(local.values()),slots)

    @lru_cache(8192)
    def details(self,base,slots):
        p = self.predictor
        chosen = p.optimum(base,slots)
        alternatives = p.possible_maps(p.top,base,slots)
        feasible = 0
        for plan in alternatives:
            all_diffs = [sum(p.profile[t,a])-sum(p.profile[t,x])
                         for (t,a,_),(_,x,_) in zip(plan,base,strict=True)]
            if sum(all_diffs)>=0 and sum(d>0 for d in all_diffs)>=2*sum(d<0 for d in all_diffs):
                feasible += 1
        rows = []
        for (t,a,b),(_,x,y) in zip(chosen,base,strict=True):
            deltas = []
            for now,prev in ((a,x),(b,y)):
                deltas.append(tuple(i-j for i,j in zip(p.profile[t,now],p.profile[t,prev],strict=True)))
            rows.append((*map(self.index.get,(t,x,a,y,b)),*deltas))
        return feasible,tuple(rows)

    def describe(self,seed,panel):
        count,rows = self.plan(seed,panel)
        p = self.predictor
        return dict(seed=seed,panel=panel,public_order=layout(seed,panel),
                    banks=p.receipt["banks"],pairs_per_bank=4096,admissible_maps=count,
                    leader_ids="one-based, predictor tie order",practice_sha256=p.receipt["sha256"],
                    hypotheses=[dict(truth=t+1,local=[x+1,y+1],targeted=[a+1,b+1],
                                     practice_pair_changes=[first,second])
                                for t,x,a,y,b,first,second in rows])


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seed",type=int,required=True)
    parser.add_argument("--panel",choices=STRUCTURED,default="pulse")
    args = parser.parse_args()
    print(json.dumps(Plans().describe(args.seed,args.panel),indent=2))
