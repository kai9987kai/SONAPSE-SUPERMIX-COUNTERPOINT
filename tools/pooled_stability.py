"""Recheck the five device and family conditions on the paired bootstrap draws.

The published crossed mean interval remains a single computation over all
draws. Bootstrap frequencies describe sensitivity and do not replace the gate.
"""
from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.special import betaincinv

from tools.audit_pooled import (ROOT,BUYERS,ORDER,PAIRS,PANELS,SUITES,check,
                                read,digest,registration,save_audit)
from tools.pooled_statistics import group_profiles,group_pairs,outcomes

PLAN = ROOT/"docs/pooled-stability-plan.md"
PEERS = ("guarded","local")
KEYS = ("wins","losses","gain_count","min_count","different_order")


def tests(w,l,minimum,n):
    """Recompute the five non-interval conditions, with empty shares at zero."""
    changed = w+l
    valid = changed>0
    win_bound = np.zeros_like(w,dtype=float)
    has_wins = w>0
    win_bound[has_wins] = betaincinv(w[has_wins],changed[has_wins]-w[has_wins]+1,.05)
    loss_bound = np.ones_like(l,dtype=float)
    not_all = l<n
    loss_bound[not_all] = 1-betaincinv(n-l[not_all],l[not_all]+1,.05)
    return dict(family=minimum>0,coverage=10*changed>=n,share=valid&(5*w>=4*changed),
                win_lower=win_bound>.5,loss_upper=loss_bound<=.05)


def evaluate(draws,counts,a,z,original):
    """One row of integer multiplicities per draw, one column per program pair."""
    # draws[replicate, family, controller]. Family means must retain ties.
    gap = draws[:,:,a]-draws[:,:,z]
    ranked = np.sign(gap.sum(axis=1))
    aggregate = np.einsum("dft,dt->df",gap,counts)
    return np.stack(((counts*(ranked>0)).sum(1),(counts*(ranked<0)).sum(1),
                     aggregate.sum(1),aggregate.min(1),(counts*(ranked!=original)).sum(1)),axis=1)


def comparisons(profiles,observed):
    for j,s in enumerate(ORDER):
        totals = sum(observed[c].sum(0) for c in SUITES[s])
        for p,panel in enumerate(PANELS):
            for b in (1,2):
                deployments = profiles[:,p,b-1]
                for buyer in (("targeted",) if j<2 else ("pooled","standard","targeted")):
                    for peer in PEERS:
                        left,right = (deployments[:,BUYERS.index(name)].astype(np.int64)
                                      for name in (buyer,peer))
                        codes,inverse = np.unique(24*left+right,return_inverse=True)
                        a,z = divmod(codes,24)
                        # Each row sends a full seed profile to exactly one pair.
                        mapping = np.eye(len(codes))[inverse.reshape(-1)]
                        yield (s,panel,b,buyer,peer),(mapping,a,z,np.sign(totals[a]-totals[z]))


def replicate(cfg,ids,observed,chunk=128):
    n,m,d = len(ids),cfg["pairs_per_family"],cfg["draws"]
    profiles,prob = group_profiles(ids)
    streams = np.random.SeedSequence(cfg["bootstrap_seed"]).spawn(9)
    seeds = np.random.default_rng(streams[0])
    grouped = [(np.random.default_rng(stream),values.astype(float),freq)
               for stream,(on,off) in zip(streams[1:],PAIRS,strict=True)
               for values,freq in [group_pairs(observed[on],observed[off])]]
    plans = dict(comparisons(profiles.reshape(len(profiles),2,2,len(BUYERS)),observed))
    check(len(plans)==64 and n*4*m<2**53,"unexpected dimensions")
    results = {key:np.empty((d,len(KEYS)),np.int64) for key in plans}
    for lo in range(0,d,chunk):
        hi = min(d,lo+chunk)
        r = hi-lo
        frequency = seeds.multinomial(n,prob,size=r).astype(float)
        panels = {}
        for (on,off),(rng,values,weights) in zip(PAIRS,grouped,strict=True):
            # Small integer sums are represented exactly in binary64.
            sample = (rng.multinomial(m,weights,size=r)@values).astype(np.int64)
            panels[on],panels[off] = sample[:,:24],sample[:,24:]
        by = {s:np.stack([panels[c] for c in SUITES[s]],axis=1) for s in ORDER}
        allocations = {}
        for key,(mapping,a,z,original) in plans.items():
            # The same seed and buyer comparison recurs across job families.
            index = key[1:]
            if index not in allocations:
                allocations[index] = (frequency@mapping).astype(np.int64)
            counts = allocations[index]
            check((counts.sum(1)==n).all(),"lost sampled multiplicity")
            results[key][lo:hi] = evaluate(by[key[0]],counts,a,z,original)
        if hi%2048==0 or hi==d:
            print("Recomputed sampled wins and ties",hi,"of",d,flush=True)
    return results


def ranges(vals):
    return np.quantile(vals,[.025,.5,.975]).tolist()


def report(cfg,rows,result):
    n,m,d = cfg["seeds"],cfg["pairs_per_family"],cfg["draws"]
    conditions = []
    joint = {}
    for key,stats in rows.items():
        s,p,b,buyer,peer = key
        expected = result[s]["panels"][p][str(b)]["contrasts"][buyer+"-"+peer]
        w,l,raw,minimum,switches = stats.T
        check(len(raw)==d and np.all(w+l<=n),"bad sampled devices")
        cross = np.quantile(raw/(4*m*n),[.025,.975]).tolist()
        check(cross==expected["crossed95"],"mean interval differs")
        rules = tests(w,l,minimum,n)
        accepted = np.logical_and.reduce(list(rules.values()))
        changed = w+l
        ratios = np.divide(w,changed,out=np.zeros_like(w,dtype=float),where=changed>0)
        data = dict(suite=s,panel=p,budget=b,buyer=buyer,peer=peer,
                    crossed=cross,changed=ranges(changed/n),win_share=ranges(ratios),
                    losses=ranges(l/n),worst_family=ranges(minimum/(n*m)),
                    different_order=ranges(switches/n),no_changes=int((changed==0).sum()),
                    five=int(accepted.sum()),failed={k:int((~v).sum()) for k,v in rules.items()})
        conditions.append(data)
        label = "inspected" if s in ORDER[:2] else "original"
        for k in (peer,"both"):
            joint.setdefault((label,buyer,k),[]).append((minimum,accepted))
    groups = []
    for (label,buyer,peer),items in sorted(joint.items()):
        check(len(items)==(16 if peer=="both" else 8),"missing comparison in group")
        floors,passes = zip(*items,strict=True)
        worst = np.min(floors,axis=0)/(m*n)
        combined = np.sum(passes,axis=0)
        groups.append(dict(workload=label,buyer=buyer,peer=peer,conditions=len(items),
                           all_five=int((combined==len(items)).sum()),worst_family_q05=float(np.quantile(worst,.05)),
                           all_families_positive=int((worst>0).sum()),
                           histogram=np.bincount(combined,minlength=len(items)+1).tolist()))
    return dict(draws=d,conditions=conditions,groups=groups)


def audit(run):
    cfg,ids,_ = registration(run)
    rows = replicate(cfg,ids,outcomes(run,cfg["pairs_per_family"]))
    doc = report(cfg,rows,read(run/"results.json"))
    return dict(format="counterpoint.paired.stability.v1",receipt=digest(run/"receipt.json"),
                checker=digest(Path(__file__)),plan=digest(PLAN),
                analysis=digest(ROOT/"tools/pooled_statistics.py"),**doc)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    start = perf_counter()
    doc = audit(args.run.resolve())
    save_audit(args.out,args.run,doc)
    print("Reproduced",len(doc["conditions"]),"crossed intervals in",round(perf_counter()-start,2),"s")
