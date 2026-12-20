"""Fit the uninspected planner from the frozen public rehearsal and public menus.

No device log, validation or test score is an input. Standard supplies only
a public forecast floor, before a real device is observed.
"""
from argparse import ArgumentParser
from itertools import combinations
from pathlib import Path
import warnings

import numpy as np
from scipy.optimize import linprog, OptimizeWarning
from scipy.sparse import block_diag,hstack

from counterpoint.io import ROOT,read,save,unpack
from sentinel import practice,survey
from sentinel.optimize import quantize
from sentinel.replay import SCALE,POLICY

PANELS = ("pulse","blackout")
DEST = ROOT/"configs/pooled-policy.json"
LENGTHS = ("single","double")
CONDITIONS = tuple((i,j) for i in range(2) for j in range(2))
SHARE,COVER,LOSS = .816,.106,.042
RATES = (1.,3.)


def design(data,panel,reference):
    prob = practice.forecast(data["practice"],False)
    contexts,rows,base = [],[],[]
    for tag,count in sorted(data["counts"][panel].items()):
        local,guard,paths = map(np.asarray,data["contexts"][tag])
        # An allowed path already protects every Guarded and Local exact
        # deployment at BOTH checkpoints. Keep all such paths across menus.
        if not np.all((guard!=0)|(paths==0)) or not np.all((local!=0)|(guard==0)):
            raise ValueError("unprotected path")
        mixture = dict(reference["policies"][panel][tag]["standard"])
        weights = [mixture.get(i,0) for i in range(len(paths))]
        if sum(weights)!=SCALE:
            raise ValueError("unknown Standard map")
        contexts.append((tag,len(paths)))
        base.extend(weights)
        pairs = []
        for old in (guard,local):
            delta = prob[:,paths]-prob[:,None,old]
            wins = delta.mean(axis=-1)
            pairs.append(np.concatenate((delta.mean(axis=2),
                (wins>0).mean(axis=2)[...,None],(wins<0).mean(axis=2)[...,None]),axis=3))
        rows.append(np.stack(pairs)*(count/data["count"]))
    # Comparator, length, budget, four bank gains + win and loss rates, option.
    gain = np.concatenate(rows,axis=2).transpose(0,1,3,4,2)
    eq = block_diag([np.ones((1,k)) for _,k in contexts],format="csr")
    return contexts,gain,eq,np.array(base,dtype=float)/SCALE


def solve(gain,eq,base,selected):
    rows,bounds,floor = [],[],[]
    def add(x,v,t=0.):
        rows.append(x)
        bounds.append(v)
        floor.append(t)
    for peer in (0,1):
        for i,j in CONDITIONS:
            values = gain[peer,i,j]
            wins,loss = values[4:]
            add(loss,LOSS)
            add(SHARE*loss-(1-SHARE)*wins,0.)
            mean = values[:4].mean(axis=0)
            if peer==0:
                add(-mean,-float(mean@base))
            if peer==1 or (i,j) in selected:
                add(-wins-loss,-COVER)
                for family in values[:4]:
                    add(-family*RATES[i],0.,1.)
            else:
                add(-mean*RATES[i],0.,1.)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore","Unrecognized options",OptimizeWarning)
        result = linprog(np.r_[np.zeros(len(base)),-1.],
            A_ub=np.column_stack((rows,floor)),b_ub=bounds,A_eq=hstack((eq,np.zeros((eq.shape[0],1)))),
            b_eq=np.ones(eq.shape[0]),bounds=[(0.,1.)]*len(base)+[(None,None)],
            method="highs-ds",options={"threads":1})
    if result.status==2:
        return None
    if not result.success:
        raise ValueError(result.message)
    return result.x


def describe(selected):
    return [LENGTHS[i]+str(j+1) for i,j in selected]


def train(data,panel,prior):
    contexts,gain,eq,base = design(data,panel,prior)
    trials,candidates = [],[]
    for n in range(4,-1,-1):
        for selected in combinations(CONDITIONS,n):
            result = solve(gain,eq,base,selected)
            trials.append(dict(required=describe(selected),margin=None if result is None else round(float(result[-1]),12)))
            if result is not None and result[-1]>1e-8:
                candidates.append((result[-1],selected,result[:-1]))
        if candidates:
            break
    if not candidates:
        raise ValueError("no practice improvement")
    margin,selected,weights = max(candidates,key=lambda v:v[0])
    offset,choice,rounded = 0,{},[]
    for tag,k in contexts:
        option = quantize(np.arange(k),weights[offset:offset+k])
        choice[tag] = option
        rounded.extend(dict(option).get(i,0)/SCALE for i in range(k))
        offset += k
    forecast = gain@rounded
    for peer in (0,1):
        for i,j in CONDITIONS:
            values = forecast[peer,i,j]
            w,l = values[4:]
            if l>LOSS+1e-6 or w<SHARE*(w+l)-1e-6:
                raise ValueError("rounded risk")
            if peer==1 or (i,j) in selected:
                if min(values[:4])<=0 or w+l<COVER-1e-6:
                    raise ValueError("rounded protection")
            if values[:4].mean()<=0 or (peer==0 and
                    values[:4].mean()<(gain[peer,i,j,:4]@base).mean()-1e-6):
                raise ValueError("rounded forecast")
    return choice,dict(selected=describe(selected),margin=round(float(margin),12),trials=trials,
                       practice_forecasts=np.round(forecast,10).tolist())


def collect():
    from challenge.domain import trace
    root = read(POLICY)
    _,sig,_ = survey.setup(lambda word:trace(word)[-1])
    public = survey.problems(sig,range(root["start"],root["start"]+root["count"]),PANELS)
    return dict(count=root["count"],start=root["start"],practice=root["practice"],**public)


def fit(data):
    root = read(POLICY)
    if (any(data[k]!=root[k] for k in ("practice","start","count"))
            or any(data["counts"][p]!=root["counts"][p] for p in PANELS)):
        raise ValueError("different public survey")
    policy,results = {},{}
    for panel in PANELS:
        policy[panel],results[panel] = train(data,panel,root)
    return dict(format="counterpoint-pooled-v1",practice=root["practice"]["sha256"],
                first=root["start"],menus=root["count"],share=SHARE,coverage=COVER,loss=LOSS,
                results=results,policies=policy)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path,help="Previously collected public survey")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    output = fit(unpack(args.cache) if args.cache else collect())
    for k,v in output["results"].items():
        print(k,len(output["policies"][k]),v["selected"],v["margin"])
    if args.verify or DEST.exists():
        if output!=read(DEST):
            raise ValueError("different public fit")
        print("Verified public fit")
    else:
        save(DEST,output)
