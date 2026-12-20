"""Numerically propose inspection-rate bounds, then verify them without the solver.

Only separating multipliers are returned. No optimizer solution is deployable.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import warnings

import numpy as np
from scipy.optimize import linprog, OptimizeWarning

from tools.pooled_rate_bound import (DEN, LENGTHS, MODES, PLAN, REPORT, ROOT, SCALE, SUITES, WINDOWS,
                                     digest, population, projection, require, source, verify)
from tools.sentinel_joint import choices
from tools.sentinel_mounts import deck, window, worker


def matrix(groups,scores,size,peers):
    """Program outcomes relative to each control. Retain installation correlations."""
    freq = np.array([w for w,_,_ in groups])
    labels = np.repeat(np.arange(len(freq)),[len(x) for _,x,_ in groups])
    columns = []
    values = []
    for peer in peers:
        for left,right in LENGTHS:
            cells = np.array([[[scores[c][k] for c in SUITES[s]] for s in (left,right)]
                              for k in range(24)],dtype=np.int64)
            delta = np.concatenate([cells[plans]-cells[base[peer]] for _,plans,base in groups])
            for k in (0,1):
                columns.extend(f"{peer}/{left}/{k+1}/{i}" for i in range(7))
                values.append(delta[:,:,k])
    def slacks(a,b):
        blocks = []
        for v in values:
            ends = [v[:,:,0]*(DEN-r)+v[:,:,1]*r for r in (a,b)]
            family = np.maximum(*[e.sum(1) for e in ends])
            low,high = (e.sum(2) for e in ends)
            changes = ((low!=0)|(high!=0)).sum(1)
            wins = ((low>0)|(high>0)).sum(1)
            losses = ((low<0)&(high<0)).sum(1)
            unit = size*DEN
            blocks.append(np.column_stack((family*20,(20*changes-8)*unit,
                                          (wins-4*losses)*4*unit,(4-20*losses)*unit)))
        return np.column_stack(blocks)
    return freq,labels,columns,slacks


def bound(freq,labels,values,unit,names):
    """Minimize the sum of per-menu maxima of one weighted combination."""
    require(values.shape==(len(labels),len(names)),"inconsistent menu matrix")
    m,n = len(names),len(freq)
    matrix = np.column_stack((values/unit,-np.eye(n)[labels]))
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore","Unrecognized options",OptimizeWarning)
        fit = linprog(np.r_[np.zeros(m),freq/freq.sum()],A_ub=matrix,b_ub=np.zeros(len(labels)),
              A_eq=np.r_[np.ones(m),np.zeros(n)][None,:],b_eq=[1.],
              bounds=[(0,None)]*m+[(None,None)]*n,method="highs-ds",options={"threads":1})
    require(fit.success,"solver error")
    if fit.fun>=0:
        return None
    x = np.maximum(fit.x[:m],0)
    weight = np.rint(x*SCALE/x.sum()).astype(np.int64)
    weight[np.argmax(weight)] += SCALE-int(weight.sum())
    require(abs(values).max()<=unit and SCALE*unit<2**63 and min(weight)>=0 and
            int(weight.sum())==SCALE,"integer range")
    by_menu = np.maximum.reduceat(values@weight,np.r_[0,np.flatnonzero(np.diff(labels))+1])
    total = sum(int(w)*int(v) for w,v in zip(freq,by_menu,strict=True))
    if total>=0:
        return None
    return dict(upper=str(total),weights={k:int(w) for k,w in zip(names,weight,strict=True) if w})


def search(parts,m,shared):
    freq,labels,columns,slacks = parts
    names = ["range/"+k for k in columns]
    if shared:
        names.extend("full/"+k for k in columns)
        full = slacks(DEN,DEN)
    found = []
    def cover(lo,hi):
        batch = slacks(lo,hi)
        proof = bound(freq,labels,np.column_stack((batch,full)) if shared else batch,80*m*DEN,names)
        if proof:
            found.append(dict(lo=lo,hi=hi,**proof))
            return None
        if hi-lo==1:
            return [lo,hi]
        mid = (lo+hi)//2
        return cover(lo,mid) or cover(mid,hi)
    next_cell = cover(0,DEN)
    return dict(excluded=found,through=found[-1]["hi"] if found else None,unresolved=next_cell)


def build():
    frozen,cfg,layout,scores,_ = source()
    counts = population(layout,cfg["seeds"],cfg["first"],2)
    data = np.frombuffer(layout,dtype=np.uint8).reshape(-1,2,4,9)
    model,identity = worker()
    menus = tuple(tuple(sorted(model.menu(m))) for m in deck(1))
    panels = {}
    size = cfg["pairs_per_family"]
    for i,p in enumerate(WINDOWS):
        groups = list(choices(model,identity,data[:,i],window(p,*menus)))
        panels[p] = {}
        for k,peers in MODES.items():
            parts = matrix(groups,scores,size,peers)
            panels[p][k] = dict(known=search(parts,size,False),shared=search(parts,size,True),
                                 targeted=projection(counts[p],scores,peers))
            print("Examined",p,k,flush=True)
    return dict(format="counterpoint.rate-limit.v1",scale=SCALE,denominator=DEN,
                receipt=frozen["receipt"],placements=frozen["placements"],plan=digest(PLAN),
                verifier=digest(ROOT/"tools/pooled_rate_bound.py"),solver=digest(Path(__file__)),
                devices=cfg["seeds"],panels=panels)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=REPORT)
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(ROOT/"runs"),"protect archives")
    result = build()
    for row in verify(result):
        print(*row,flush=True)
    if args.out.exists():
        require(result==json.loads(args.out.read_bytes()),"different limit record")
    else:
        with args.out.open("x",encoding="utf-8",newline="\n") as f:
            json.dump(result,f,indent=2)
            f.write("\n")
