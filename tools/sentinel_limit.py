"""How often could *any* adaptive buyer change a Guarded result?

Counterfactual analysis only. Read fixed task counts after sealing. Give even an
oracle that knows those counts the entire menu at every step, including repeats.
It cannot know the installed wiring except through the purchased answers.
"""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from math import ceil
from pathlib import Path

import numpy as np

from tools.audit_sentinel import registration,save_audit,check,read,digest,SUITES
from tools.sentinel_mounts import SCHEDULED,deck,window,checked,worker


class Bound:
    def __init__(self,model,physical):
        self.m = model
        self.wire = {i:model.wirings[connector] for connector,i in physical.items()}
        self.relative = {u:{d:model.relative[t,d] for d in self.wire.values()}
                         for u,t in self.wire.items()}

    @lru_cache(16384)
    def parts(self,mask,slot):
        """All possible observation partitions of the surviving leaders."""
        cuts = self.m.outcomes(mask)
        return tuple(set(cuts[i] for i in slot))

    @lru_cache(131072)
    def attainable(self,mask,remaining,values):
        """Return the set of attainable (wins, losses) pairs over supported truths."""
        if not remaining or mask.bit_count()==1:
            deployed = mask & -mask
            return frozenset([(sum(bool(up & deployed) for _,up,_ in values),
                               sum(bool(down & deployed) for _,_,down in values))])
        result = set()
        for blocks in self.parts(mask,remaining[0]):
            options = {(0,0)}
            for subset in blocks:
                here = tuple(v for v in values if subset & v[0])
                if not here:
                    continue
                child = self.attainable(subset,remaining[1:],here)
                options = {(a+x,b+y) for a,b in options for x,y in child}
            result.update(options)
        return frozenset(result)

    def contract(self,group,counts):
        """Conditional payoff for a deployment for each possible physical truth."""
        rows = []
        for u,old in group:
            t = self.wire[u]
            up = sum(d for d,i in self.relative[u].items() if counts[i]>counts[old])
            down = sum(d for d,i in self.relative[u].items() if counts[i]<counts[old])
            rows.append((t,up,down))
        return tuple(sorted(rows))

    def exact(self,group,slots):
        values = tuple(sorted((self.wire[u],self.wire[u],0) for u in group))
        return max(w for w,l in self.attainable(self.m.top,slots,values))

    def analyze(self,grouped,slots,counts):
        hist = Counter()
        for group,weight in grouped.items():
            options = self.attainable(self.m.top,slots,self.contract(group,counts))
            check((0,0) in options and all(0<=w+l<=4 for w,l in options),
                  "Guarded should always be attainable")
            hist[options] += weight
        return envelope(hist)


class ScoreBounds:
    """Optimistic score limits. No maximizing question or deployment is exported.

    Each suite can have its own omniscient buyer. Unrestricted ceiling relaxes
    all cross-checkpoint constraints. Safe limits enforce all exact promises
    at both checkpoints but drop the population loss, family and share targets.
    """
    def __init__(self,oracle,scores):
        self.o = oracle
        self.totals = np.array([[sum(s[c]["complete"] for c in fields) for s in scores]
                                for fields in SUITES.values()],np.int64)
        self.select = {t:{i:d for d,i in mapping.items()} for t,mapping in oracle.relative.items()}
        self.truth = {t:u for u,t in oracle.wire.items()}
        check(all(len(v)==24 for v in self.select.values()),"ambiguous port translation")

    @lru_cache(65536)
    def relaxed(self,mask,slots,truths):
        """For each suite, maximize complete counts summed over the possible truths."""
        if not slots or mask.bit_count()==1:
            d = mask & -mask
            indices = [self.o.relative[self.truth[t]][d] for t in truths]
            return self.totals[:,indices].sum(1)
        best = np.zeros(len(SUITES),np.int64)
        for blocks in self.o.parts(mask,slots[0]):
            value = np.zeros(len(SUITES),np.int64)
            for block in blocks:
                active = tuple(t for t in truths if t & block)
                if active:
                    value += self.relaxed(block,slots[1:],active)
            np.maximum(best,value,out=best)
        return best

    @lru_cache(1024)
    def safe(self,slots,rows):
        """Optimize over feasible four-question maps preserving Guarded exact recoveries."""
        guard = tuple(sorted((self.o.wire[u],self.select[u][g],self.select[u][h]) for u,g,h in rows))
        maps = self.o.m.inverse(self.o.m.top,guard,slots)
        check(guard in maps,"missing legal guarded map")
        def index(t,d):
            return self.o.relative[self.truth[t]][d]
        options = np.array([[[index(t,x),index(t,y)] for t,x,y in plan] for plan in maps])
        scores = self.totals[:,options].sum(axis=2)
        return scores.max(axis=1),scores.sum(axis=2).max(axis=1)

    def limits(self,rows,slots):
        grouped = Counter(tuple(sorted(map(tuple,menu))) for menu in rows[:,:,:3].tolist())
        unrestricted = np.zeros((len(SUITES),2),np.int64)
        safe = np.zeros_like(unrestricted)
        joint = np.zeros(len(SUITES),np.int64)
        for key,weight in grouped.items():
            possible = tuple(sorted(self.o.wire[u] for u,_,_ in key))
            for k in (0,1):
                unrestricted[:,k] += self.relaxed(self.o.m.top,slots[:2*(k+1)],possible)*weight
            both,total = self.safe(slots,key)
            safe += both*weight
            joint += total*weight
        def measured(i):
            return self.totals[:,rows[:,:,i:i+2]].sum(axis=(1,2))
        baselines = {k:measured(j) for j,k in ((1,"guarded"),(3,"targeted"),(5,"standard"),(7,"local"))}
        for name in ("guarded","targeted","standard"):
            payoff = baselines[name]
            check(np.all(payoff<=safe) and np.all(payoff.sum(axis=1)<=joint),"safe ceiling exceeded")
        check(np.all(safe<=unrestricted) and np.all(joint<=safe.sum(axis=1)),"inconsistent oracle ceiling")
        data = {}
        for i,s in enumerate(SUITES):
            den = int(4*len(rows)*self.totals[i,0])
            data[s] = [dict(seed_placement_pairs=den,relaxed=int(unrestricted[i,k]),
                            protected=int(safe[i,k]),joint_sum=int(joint[i]),
                            **{name:int(v[i,k]) for name,v in baselines.items()})
                       for k in (0,1)]
        return data


def envelope(hist):
    """Upper bound on changed mass subject to wins >= 4 losses in expectation."""
    size = 4*sum(hist.values())
    # Each set is for four equiprobable orientations. At nonnegative multiplier
    # h, D+h(W-4L) upper-bounds D on a population satisfying W>=4L.
    # A convex piecewise-linear envelope has a minimum at zero or a crossing.
    candidates = {Fraction(0)}
    for options in hist:
        lines = [(w+l,w-4*l) for w,l in options]
        for a,b in lines:
            for c,d in lines:
                if d!=b and (a-c)*(d-b)>0:
                    candidates.add(Fraction(a-c,d-b))
    def total(h):
        return sum(cnt*max(w+l+h*(w-4*l) for w,l in options)
                   for options,cnt in hist.items())
    best = min(candidates,key=lambda h:(total(h),h))
    cap = total(best)/size
    # If the gate passes on random realizations then W-L >= ceil(.06 n).
    # For t>0, exp(t*(W-L)) is nonnegative and factorizes across independent
    # random orientations. Upper bound each factor by its best adaptive policy.
    ts = np.arange(0,2501,dtype=np.float64)/1000
    n = size//4
    need = (n+9)//10
    threshold = (3*need+4)//5
    log_prob = -ts*threshold
    for options,cnt in hist.items():
        log_prob += cnt*np.log(np.maximum.reduce(
            [(w*np.exp(ts)+l*np.exp(-ts)+(4-w-l))/4 for w,l in options]))
    amount = sum(cnt*max(w-l for w,l in options) for options,cnt in hist.items())
    safe = sum(cnt*max(w for w,l in options if not l) for options,cnt in hist.items())
    k = int(np.argmin(log_prob))
    return dict(expected_changed_ceiling=float(cap),ratio=[cap.numerator,cap.denominator],
                multiplier=[best.numerator,best.denominator],population_can_meet_coverage=cap>=Fraction(1,10),
                maximum_net=amount/size,maximum_lossless_wins=safe/size,
                independent_log10_bound=float(log_prob[k]/np.log(10)),exponent=float(ts[k]),
                min_net_count=threshold,patterns=[dict(possible=sorted(map(list,v)),menus=c)
                    for v,c in sorted(hist.items(),key=lambda item:sorted(item[0]))])


def projections(pairs,totals,n):
    x,y = pairs
    a,b = totals[x],totals[y]
    diff = a-b
    return dict(wins=int((diff>0).sum()),ties=int((diff==0).sum()),
                losses=int((diff<0).sum()),gain=float(diff.mean()/n),
                recovered=int(((x==0)&(y!=0)).sum()),lost=int(((x!=0)&(y==0)).sum()))


def analyze(run,paths):
    cfg,ids,_ = registration(run)
    mounted = checked(paths,run,ids)
    scores = read(run/"scores.json.gz")
    model,physical = worker()
    oracle = Bound(model,physical)
    scores_upper = ScoreBounds(oracle,scores)
    slot_types = tuple(tuple(sorted(model.menu(menu))) for menu in deck(1))
    results = {}
    for panel,rows in zip(SCHEDULED,mounted.transpose(1,0,2,3),strict=True):
        slots = window(panel,*slot_types)
        results[panel] = {}
        limits = scores_upper.limits(rows,slots)
        for checkpoint in (1,2):
            prefix = slots[:2*checkpoint]
            counts = Counter(tuple(sorted(zip(w,g,strict=True))) for w,g in zip(
                           rows[:,:,0].tolist(),rows[:,:,checkpoint].tolist(),strict=True))
            layouts = Counter(tuple(a for a,b in key) for key in counts)
            maximum = {k:oracle.exact(k,prefix) for k in layouts}
            exact = sum(maximum[tuple(a for a,b in group)]*n for group,n in counts.items())
            result = dict(menus=len(rows),contexts=len(counts),max_exact=exact,
                          guarded_exact=int((rows[:,:,checkpoint]==0).sum()),
                          inspected_exact=int((rows[:,:,checkpoint+2]==0).sum()),
                          standard_exact=int((rows[:,:,checkpoint+4]==0).sum()),
                          local_exact=int((rows[:,:,checkpoint+6]==0).sum()),suites={})
            check(max(result[k] for k in ("guarded_exact","inspected_exact","standard_exact",
                                          "local_exact"))<=exact,"exact ceiling exceeded")
            for suite,families in SUITES.items():
                pooled = [sum(s[c]["complete"] for c in families) for s in scores]
                n = sum(scores[0][c]["groups"] for c in families)
                limit = oracle.analyze(counts,prefix,pooled)
                evidence = {}
                for method,offset in (("targeted",2),("standard",4)):
                    choice = rows[:,:,checkpoint+offset]
                    primary = rows[:,:,checkpoint]
                    for peer,baseline in (("guarded",primary),("local",rows[:,:,checkpoint+6])):
                        measure = projections((choice,baseline),np.array(pooled),n)
                        check(measure["lost"]==0,"exact loss on a supported device")
                        if peer=="guarded":
                            check(measure["wins"]-measure["losses"]<=
                                  round(len(rows)*4*limit["maximum_net"]),"net bound exceeded")
                        evidence[method+"-"+peer] = measure
                result["suites"][suite] = dict(bound=limit,all_orientations=evidence,
                                                scores=limits[suite][checkpoint-1])
            results[panel][str(checkpoint)] = result
            print(panel,checkpoint,exact,result["guarded_exact"],
                  {s:round(v["bound"]["expected_changed_ceiling"]*100,3)
                   for s,v in result["suites"].items()},flush=True)
    return dict(format="counterpoint-mounting-bounds-v11",receipt=digest(run/"receipt.json"),
                placements=digest(paths),menus=len(mounted),orientations=4,panels=results,
                checker=digest(Path(__file__)),generator=digest(Path(__file__).with_name("sentinel_mounts.py")))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("run","placements","out"):
        parser.add_argument("--"+key,type=Path,required=True)
    args = parser.parse_args()
    save_audit(args.out,args.run,analyze(args.run,args.placements))
