"""Post-study conditional opportunity check on the paired jobs and public menus.

Only the diagnostic consumes scores. All four placements are evaluated before
loading any job counts. No maximizing policy is returned or used as a buyer.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import gzip
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np

from tools.audit_pooled import (PANELS,BUYERS,ROOT,SUITES,pick,check,read,digest,registration,
                                 save_audit)
from tools.sentinel_mounts import deck,public,window,worker
from tools import sentinel_joint as joint,sentinel_limit as limit,sentinel_frontier as frontier

ORDER = ("guarded","targeted","pooled","local")


@lru_cache(1)
def policy():
    return read(ROOT/"configs/pooled-policy.json")["policies"]


def simulate(seed):
    model,identity = worker()
    offers = deck(seed)
    menus = tuple(model.menu(w) for w in offers)
    data = bytearray()
    for panel in PANELS:
        drawings = public(seed,panel)
        support = sum(model.wirings[d] for d in drawings)
        windows = window(panel,*offers)
        options = window(panel,*menus)
        slots = tuple(tuple(sorted(m)) for m in options)
        local = model.deployments(seed,support,options,windows)
        guard = model.deployments(seed,support,options,windows,local)
        args = slots,tuple(local.values()),tuple(guard.values())
        targeted,_ = model.plan_for(seed,panel,*args)
        tag,paths = model.catalogue(*args)
        pooled,_ = pick(policy(),seed,panel,tag,paths,args[2])
        plans = dict(local=local,guarded=guard,pooled={r[0]:r for r in pooled},
                     targeted={r[0]:r for r in targeted["targeted"]})
        for d in drawings:
            truth = model.wirings[d]
            data.append(identity[d])
            for name in ORDER:
                for k in (1,2):
                    target = plans[name][truth][k]
                    if name in ("pooled","targeted"):
                        check(truth==target or (truth!=local[truth][k] and truth!=guard[truth][k]),
                              "lost exact recovery")
                    data.append(model.relative[truth,target])
    return bytes(data)


def population(cfg,ids,workers):
    buf = bytearray()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        seeds = range(cfg["first"],cfg["first"]+cfg["seeds"])
        for i,b in enumerate(pool.map(simulate,seeds,chunksize=128),1):
            buf.extend(b)
            if not i%4096 or i==len(ids):
                print("Evaluated all public placements",i,"of",len(ids),flush=True)
    mounts = np.frombuffer(buf,np.uint8).reshape(len(ids),2,4,9)
    indices = [BUYERS.index(a) for a in ORDER]
    installed = ids[:,:,:,indices].transpose(0,1,3,2).reshape(len(ids),2,8)
    check(np.all(np.any(np.all(mounts[:,:,:,1:]==installed[:,:,None,:],axis=3),axis=2)),
          "installation outside public possibilities")
    return mounts


def joint_workloads(groups,raw):
    """Could the same pre-purchase plan work with and without the two checks?"""
    labels,blocks,unit = joint.constraints(groups,("long","short","double","single"),raw)
    original = ("double","single")
    output = {}
    for mode in ("checked_guarded","checked_both","checked_both_original_local"):
        keep = [j for j,(peer,s,_,_) in enumerate(labels)
                if (s not in original and (peer=="guarded" or mode!="checked_guarded"))
                or (peer=="local" and mode=="checked_both_original_local")]
        means = {(s,b):[j for j,(p,t,a,f) in enumerate(labels)
                        if p=="guarded" and t==s and a==b and f in SUITES[s]]
                 for s in original for b in (1,2)}
        selected = []
        for weight,options in blocks:
            cols = []
            for indices in means.values():
                values = options[:,indices].sum(axis=1)
                check(len(indices)==4 and not (values%4).any(),"nonintegral family average")
                cols.append(values//4)
            selected.append((weight,np.column_stack([options[:,keep],*cols])))
        names = [labels[j] for j in keep]+[("guarded",s,b,"mean") for s,b in means]
        full = joint.optimize(selected,unit,names)
        baseline = joint.optimize([(w,rows[:,keep]) for w,rows in blocks],unit,names[:-4])
        # A negative weighted sum bounds the worst original gain for any policy
        # satisfying all non-mean conditions. Those terms contribute >= 0.
        mass = sum(v for k,v in full["nonzero_weights"].items() if k.endswith("/mean"))
        if full["upper"]<0 and mass and baseline["status"]=="open":
            denominator = sum(w for w,_ in blocks)*unit*mass
            full["worst_original_gain_upper"] = [full["upper"],denominator]
        output[mode] = dict(without_original_guarded=baseline,with_original_means=full)
    return output


def bounds(rows,model,identity,raw,panel):
    oracle = limit.Bound(model,identity)
    ceilings = limit.ScoreBounds(oracle,raw)
    menus = tuple(tuple(sorted(model.menu(m))) for m in deck(1))
    slots = window(panel,*menus)
    upper = ceilings.limits(rows,slots)
    protected = list(joint.choices(model,identity,rows,slots))
    check(sum(w for w,_,_ in protected)==len(rows),"missing public context")
    constraints = {name:joint.screen(protected,suites,raw) for name,suites in joint.PAIRS.items()}
    leaders = frontier.ordering()
    values = {s:np.array([sum(v[c]["complete"] for c in cells) for v in raw],np.int64)
              for s,cells in SUITES.items()}
    by_budget = {}
    for b in (1,2):
        prefix = slots[:2*b]
        count = Counter(tuple(sorted(zip(w,g,strict=True))) for w,g in zip(
                        rows[:,:,0].tolist(),rows[:,:,b].tolist(),strict=True))
        exact = sum(n*oracle.exact(tuple(t for t,_ in group),prefix) for group,n in count.items())
        item = dict(max_exact=exact,suites={})
        for name,scores in values.items():
            estimate = oracle.analyze(count,prefix,scores)
            ceiling = upper[name][b-1]
            # ScoreBounds uses the V11 position name. Here those slots held Pooled.
            ceiling["pooled"] = ceiling.pop("standard")
            projected = {}
            for j,buyer in enumerate(ORDER[1:3],1):
                for peer,k in (("guarded",0),("local",6)):
                    pred = limit.projections((rows[:,:,b+2*j],rows[:,:,b+k]),scores,int(scores[0]))
                    check(not pred["lost"],"exact protection")
                    if peer=="guarded":
                        check(pred["wins"]-pred["losses"]<=round(4*len(rows)*estimate["maximum_net"]),
                              "net bound violation")
                    projected[buyer+"-"+peer] = pred
            item["suites"][name] = dict(bound=estimate,scores=ceiling,projections=projected)
        item["frontier"] = frontier.check_panel(panel,rows,item,values,leaders,b)
        by_budget[str(b)] = item
    return dict(contexts=len(protected),simultaneous=constraints,budgets=by_budget,
                shared_workload_plan=joint_workloads(protected,raw))


def audit(run,workers,placements=None):
    cfg,ids,_ = registration(run)
    mounts = population(cfg,ids,workers)
    if placements is not None:
        check(not placements.resolve().is_relative_to(run.resolve()),"protect sealed study")
        if placements.exists():
            check(gzip.decompress(placements.read_bytes())==mounts.tobytes(),"different orientations")
        else:
            placements.parent.mkdir(exist_ok=True,parents=True)
            with placements.open("xb") as f:
                f.write(gzip.compress(mounts.tobytes(),compresslevel=6,mtime=0))
    model,identity = worker()
    records = read(run/"scores.json.gz")
    raw = [{c:values[i] for c,values in records.items()} for i in range(24)]
    results = {}
    for i,panel in enumerate(PANELS):
        result = bounds(mounts[:,i],model,identity,raw,panel)
        results[panel] = result
        print(panel,{k:v["with_local"]["limit"] for k,v in result["simultaneous"].items()},flush=True)
    deps = ("audit_pooled","sentinel_mounts","sentinel_limit","sentinel_joint","sentinel_frontier",
            "sentinel_wiring")
    return dict(analysis="exploratory conditional ceilings",receipt=digest(run/"receipt.json"),
                checker=digest(Path(__file__)),dependencies={k:digest(ROOT/f"tools/{k}.py") for k in deps},
                seeds=len(ids),orientations=4,order=list(ORDER),placements=sha256(mounts).hexdigest(),
                leaders=list(frontier.ordering()),scale=joint.SCALE,panels=results)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--workers",type=int,choices=(1,2,3,4),default=1)
    parser.add_argument("--placements",type=Path,help="write or check a separate public placement archive")
    args = parser.parse_args()
    start = perf_counter()
    report = audit(args.run.resolve(),args.workers,args.placements)
    save_audit(args.out,args.run,report)
    print("Matched independent placement bounds in",round(perf_counter()-start,2),"s")
