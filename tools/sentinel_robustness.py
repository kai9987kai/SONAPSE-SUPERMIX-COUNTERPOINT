"""Disjoint replication halves and fresh simultaneous lower endpoints for V11.

See docs/v11-diagnostic-plan.md. Does not train or select any policy.
"""
from argparse import ArgumentParser
from pathlib import Path

import numpy as np

from balance.stats import gate
from counterpoint.io import write
from tools.audit_sentinel import (registration,collect,read,check,digest,save_audit,ROOT,
                                  SUITES,COMMON,ARMS)
from tools.report_sentinel import csv_bytes,failures,PRIMARY

KEY = 61379611
QUANTILES = (.05/8, .025, .975)
BUYERS = ("targeted","standard","guarded","local")


def profiles(ids):
    """Retain seed dependencies across arms, schedules and budgets."""
    packed = ids[:,[tuple(COMMON).index(p) for p in PRIMARY],:2,:]
    selected = packed[:,:,:,[ARMS.index(a) for a in BUYERS]].reshape(len(ids),-1)
    assignments, multiplicity = np.unique(selected,axis=0,return_counts=True)
    views = {
        (p,b,arm): assignments[:,i] for i,(p,b,arm) in enumerate(
            (p,b,a) for p in PRIMARY for b in (1,2) for a in BUYERS)
    }
    return views,multiplicity


def outcomes(clean):
    """One code per complete pair. A merged bin has that pair's full program outcome."""
    by = {}
    for scope,fields in SUITES.items():
        hist = []
        for c in fields:
            v = np.ascontiguousarray(clean[c],np.uint8)
            unique,counts = np.unique(v.view("V24").reshape(-1),return_counts=True)
            patterns = unique.view(np.uint8).reshape(-1,24).astype(np.int64)
            check(np.array_equal(counts@patterns,v.sum(0)),"pair histogram")
            hist.append((patterns,counts))
        by[scope] = hist
    return by


def entries(views,mult,hist):
    tests = {}
    for suite,cells in SUITES.items():
        subject = "targeted" if suite in ("long","short") else "standard"
        totals = [q@values for values,q in hist[suite]]
        groups = [int(q.sum()) for _,q in hist[suite]]
        check(len(set(groups))==1,"unmatched family sizes")
        for p in PRIMARY:
            for b in (1,2):
                for rival in ("guarded","local"):
                    a = views[p,b,subject]
                    z = views[p,b,rival]
                    diffs = np.array([v[a]-v[z] for v in totals])
                    per_seed = diffs.sum(axis=0)
                    n = int(mult.sum())
                    cases = sum(groups)
                    by = (diffs@mult)/(n*np.array(groups))
                    details = dict(by_cell=dict(zip(cells,by.tolist())),
                                   wins=int(mult[per_seed>0].sum()),ties=int(mult[per_seed==0].sum()),
                                   losses=int(mult[per_seed<0].sum()),gain=float((per_seed@mult)/(n*cases)))
                    tests[suite,p,b,subject,rival] = (a,z,n*cases,details)
    return tests


def paired(views, mult, hist, reps, stream):
    """Sample multinomial frequencies directly, with shared seeds across suites."""
    tests = entries(views,mult,hist)
    draws = {key:np.empty(reps,dtype=np.float64) for key in tests}
    seed_stream,*pair_streams = stream.spawn(1+sum(map(len,hist.values())))
    seeds = np.random.default_rng(seed_stream)
    streams = iter(map(np.random.default_rng,pair_streams))
    samplers = {s:[(next(streams),patterns,int(q.sum()),q/q.sum()) for patterns,q in rows]
                for s,rows in hist.items()}
    size = int(mult.sum())
    for start in range(0,reps,256):
        step = min(reps-start,256)
        weights = seeds.multinomial(size,mult/size,size=step)
        scores = {}
        for s,rows in samplers.items():
            scores[s] = sum(rng.multinomial(n,prob,size=step)@data for rng,data,n,prob in rows)
        for key,(a,z,den,_) in tests.items():
            v = scores[key[0]]
            gap = np.einsum("ij,ij->i",v[:,a]-v[:,z],weights)
            draws[key][start:start+step] = gap/den
    for key,(_,_,_,point) in tests.items():
        bound,lo,hi = np.quantile(draws[key],QUANTILES,method="linear").tolist()
        point["crossed95"] = [lo,hi]
        g = gate(point,SUITES[key[0]])
        yield key,point,g,dict(bonferroni_lower=bound,crossed_lower=lo,crossed_upper=hi)


def slices(n):
    check(n>1 and n%2==0,"expected equal halves")
    return (slice(None),slice(None,n//2),slice(n//2,None))


def robustness(run):
    cfg,ids,_ = registration(run)
    dev = read(run/"start.json")["mode"]=="development"
    clean = collect(run,dev)
    reps = 512 if dev else 20_000
    frozen = {s:read(run/f"{s}-contrast.json.gz")["panels"] for s in SUITES}
    rows = []
    counts = {}
    streams = np.random.SeedSequence(KEY).spawn(3)
    for k,which in enumerate(("full","first","second")):
        seeds = slices(len(ids))[k]
        views,mult = profiles(ids[seeds])
        sample = {c:v[slices(len(v))[k]] for c,v in clean.items() if any(c in x for x in SUITES.values())}
        hist = outcomes(sample)
        counts[which] = dict(profiles=len(mult),seeds=int(mult.sum()),first=cfg["seeds"][seeds][0],
                             last=cfg["seeds"][seeds][-1],pairs=sum(map(len,sample.values())))
        print("Resampling",which,counts[which],flush=True)
        for key,point,g,ends in paired(views,mult,hist,reps,streams[k]):
            s,p,b,a,z = key
            if not k:
                locked = frozen[s][p][str(b)][a+"-"+z]
                check(all(locked[x]==point[x] for x in ("wins","ties","losses","gain")) and
                      all(locked["by_cell"][c]==v for c,v in point["by_cell"].items()),
                      "reconstructed full sample differs")
            n = int(mult.sum())
            rows.append(dict(sample=which,suite=s,panel=p,budget=b,candidate=a,comparator=z,
                             seeds=n,pairs=sum(len(sample[c]) for c in SUITES[s]),gain=point["gain"],
                             min_family=min(point["by_cell"].values()),**ends,
                             wins=point["wins"],ties=point["ties"],losses=point["losses"],**g,
                             failed=failures(point,g,SUITES[s],n)))
    for full,a,b in zip(rows[:32],rows[32:64],rows[64:],strict=True):
        check(full["seeds"]==a["seeds"]+b["seeds"] and full["pairs"]==a["pairs"]+b["pairs"],
              "unbalanced replication halves")
    return rows,dict(analysis="secondary",mode="development" if dev else "locked",
                     receipt=digest(run/"receipt.json"),plan=digest(ROOT/"docs/v11-diagnostic-plan.md"),
                     generator=digest(Path(__file__)),seed=KEY,replicates=reps,
                     quantiles=list(QUANTILES),sets=counts,comparisons=len(rows))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    check(not args.out.resolve().is_relative_to(args.run.resolve()),"output inside sealed run")
    results,record = robustness(args.run)
    filename = args.out/"replication.csv"
    data = csv_bytes(results)
    if filename.exists():
        check(filename.read_bytes()==data,"existing replications differ")
    else:
        write(filename,data)
    save_audit(args.out/"replication.json",args.run,dict(record,table=digest(filename)))
    print(record["comparisons"],"rows",record["replicates"],"draws per comparison")
