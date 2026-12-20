"""Post-study limits on simultaneous changes that preserve exact recoveries.

Outcomes are integrated over four equiprobable public orientations. Only
certificate summaries are saved. No optimized policy is exported or used.
"""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from tools.audit_sentinel import SUITES,read,digest,check,save_audit,registration
from tools.sentinel_mounts import SCHEDULED,checked,deck,window,worker

PAIRS = {"inspected":("long","short"),"original":("double","single")}
RULES = ("coverage","share","loss")
SCALE = 1<<22


def choices(model,wire,mounts,slots):
    """Every surviving plan must contain both protected deployment checkpoints."""
    inverse = {i:model.wirings[k] for k,i in wire.items()}
    physical = {u:{model.relative[t,d]:d for d in inverse.values()} for u,t in inverse.items()}
    observed = Counter(tuple(sorted(map(tuple,item[:,[0,1,2,7,8]].tolist()))) for item in mounts)
    for group,n in sorted(observed.items()):
        by_truth = {inverse[u]:(u,a,b,l,m) for u,a,b,l,m in group}
        promises = tuple((t,physical[u][a],physical[u][b])
                         for t,(u,a,b,l,m) in sorted(by_truth.items()))
        possible = model.inverse(model.top,promises,slots)
        check(promises in possible,"Guarded not reachable")
        options = []
        for plan in sorted(possible):
            check([r[0] for r in plan]==[r[0] for r in promises],"wrong support order")
            options.append([[model.relative[t,d],model.relative[t,e]] for t,d,e in plan])
        base = np.array([v[1:] for _,v in sorted(by_truth.items())])
        candidates = np.array(options)
        check(candidates.shape[1:]==(4,2) and
              np.all((base[None,:,:2]!=0)|(candidates==0)),"lost a Guarded exact result")
        yield n,candidates,{"guarded":base[:,:2],"local":base[:,2:]}


def constraints(groups,suites,raw):
    """Integer slack columns all use denominator 4 x 20 x one family size."""
    fields = [c for s in suites for c in SUITES[s]]
    n, = set(raw[0][c]["groups"] for c in fields)
    names = []
    blocks = []
    for weight,options,baselines in groups:
        tests = {}
        for peer,reference in baselines.items():
            for suite in suites:
                cells = SUITES[suite]
                totals = np.array([[row[c]["complete"] for c in cells] for row in raw],np.int64)
                diff = totals[options]-totals[reference]
                for j in (0,1):
                    gains = diff[:,:,j,:]
                    for c,v in zip(cells,gains.sum(axis=1).T,strict=True):
                        tests[peer,suite,j+1,c] = 20*v
                    delta = gains.sum(axis=2)
                    w,l = (delta>0).sum(1),(delta<0).sum(1)
                    tests[peer,suite,j+1,"coverage"] = (20*(w+l)-8)*n
                    tests[peer,suite,j+1,"share"] = 4*(w-4*l)*n
                    tests[peer,suite,j+1,"loss"] = (4-20*l)*n
        if not names:
            names = list(tests)
        check(list(tests)==names,"inconsistent tests")
        blocks.append((weight,np.stack(list(tests.values()),axis=1)))
    return names,blocks,80*n


def optimize(blocks,unit,names):
    """An LP proposes a mixture and a separating vector. Check both with integers."""
    m = len(names)
    freq = np.array([w for w,_ in blocks],np.int64)
    sizes = [len(b) for _,b in blocks]
    den = int(freq.sum())*unit
    scale = SCALE
    check(scale*den<2**61 and all(int(np.abs(b).max())<=unit for _,b in blocks),
          "certificate integer bound")
    values = np.concatenate([b*w for w,b in blocks])
    eq = np.repeat(np.eye(len(blocks)),sizes,axis=1)
    # One probability distribution per menu. Maximize the smallest expected slack.
    fit = linprog(np.r_[np.zeros(len(values)),-1.0],
                  A_ub=np.column_stack((-values.T/den,np.ones(m))),b_ub=np.zeros(m),
                  A_eq=np.column_stack((eq,np.zeros(len(blocks)))),b_eq=np.ones(len(blocks)),
                  bounds=[(0,None)]*len(values)+[(None,None)],method="highs-ds")
    check(fit.success,"failed to optimize opportunity bounds")
    # Use exactly normalized nonnegative integer weights. Existence of a
    # feasible point provides no guarantee of a positive bootstrap endpoint.
    def integral(v):
        x = np.maximum(0,v)
        check(x.sum()>0,"empty certificate")
        z = np.rint(scale*x/x.sum()).astype(np.int64)
        z[np.argmax(z)] += scale-int(z.sum())
        check(z.min()>=0 and z.sum()==scale,"invalid rounded weights")
        return z
    mix = np.concatenate([integral(x) for x in np.split(fit.x[:-1],np.cumsum(sizes)[:-1])])
    witness = mix@values
    strict = np.array([key[-1] not in RULES for key in names])
    attainable = bool((witness>=0).all() and (witness[strict]>0).all())
    y = integral(-fit.ineqlin.marginals)
    bound = sum(w*int(np.max(b@y)) for w,b in blocks)
    excluded = bound<0 or (bound==0 and bool(y[strict].any()))
    check(int(witness.min())<=bound and not (attainable and excluded),"inconsistent certificate")
    return dict(status="excluded" if excluded else "open" if attainable else "boundary",
                denominator=den*scale,lower=int(witness.min()),upper=bound,
                nonzero_weights={"/".join(map(str,k)):int(v)
                                 for k,v in zip(names,y,strict=True) if v})


def screen(groups,suites,raw):
    names,blocks,unit = constraints(groups,suites,raw)
    cells = [(s,b) for s in suites for b in (1,2)]
    result = {}
    for preserve in (False,True):
        rows = {}
        for size in (1,2,3,4):
            for subset in combinations(cells,size):
                keep = [i for i,(peer,s,b,_) in enumerate(names)
                        if (peer=="guarded" and (s,b) in subset) or (preserve and peer=="local")]
                selected = [(w,a[:,keep]) for w,a in blocks]
                item = optimize(selected,unit,[names[i] for i in keep])
                key = ",".join(s+str(b) for s,b in subset)
                rows[key] = item
        possible = [k for k,v in rows.items() if v["status"]!="excluded"]
        limit = max([0]+[len(k.split(",")) for k in possible])
        result["with_local" if preserve else "guarded"] = dict(
            limit=limit,open_sets=[k for k in possible if len(k.split(","))==limit],tests=rows)
    return result


def study(run,placements):
    _,ids,_ = registration(run)
    mounts = checked(placements,run,ids)
    model,wire = worker()
    menus = tuple(tuple(sorted(model.menu(m))) for m in deck(1))
    raw = read(run/"scores.json.gz")
    panels = {}
    for panel in ("pulse","blackout"):
        groups = list(choices(model,wire,mounts[:,SCHEDULED.index(panel)],window(panel,*menus)))
        check(sum(w for w,_,_ in groups)==len(ids),"missing menu")
        record = {label:screen(groups,suites,raw) for label,suites in PAIRS.items()}
        panels[panel] = dict(contexts=len(groups),**record)
        for label,values in record.items():
            print(panel,label,{k:v["limit"] for k,v in values.items()},flush=True)
    return dict(analysis="post-hoc conditional upper bounds",receipt=digest(run/"receipt.json"),
                placements=digest(placements),checker=digest(Path(__file__)),scale=SCALE,
                seeds=len(ids),orientations=4,panels=panels)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ("run","placements","out"):
        parser.add_argument("--"+arg,type=Path,required=True)
    args = parser.parse_args()
    save_audit(args.out,args.run,study(args.run,args.placements))
