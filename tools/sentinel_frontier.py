"""Cross-check V11 opportunity bounds by enumerating complete deployment maps.

Derive the vote of each leading program directly from physical input words.
Independently optimize coverage at the required share and share at the
required coverage. This script has no question selection or campaign role.
"""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from functools import lru_cache
import gzip
from itertools import permutations,product
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from challenge.learn import ACCESS,PROBES,probe_word
from sentinel import replay
from tools.audit_sentinel import SUITES,read,digest,check,save_audit
from tools.audit_v2 import truth

SCHEDULES = ("pulse","blackout","duplex","rotary","eclipse","outage")
PORTS = (4,5,6,8)
ORDERS = tuple(permutations(PORTS))


def ordering():
    sig = tuple(tuple(truth(path+w)[-1] for w in PROBES) for path in ACCESS)
    predictor = replay.space(sig)
    ranks = replay.roles(predictor,sig)
    check(set(ranks)==set(ORDERS) and len(set(ranks.values()))==24,"leaders")
    return tuple(ORDERS.index(k) for k in sorted(ranks,key=ranks.get))


def response(key,question):
    s,e,j = question
    event = key[PORTS.index(e)] if e in PORTS else e
    return truth(probe_word((s,event),j))[-1]


@lru_cache(8)
def votes(menu):
    return tuple(set(tuple(response(key,q) for key in ORDERS) for q in menu))


@lru_cache(8192)
def cuts(slot,current):
    # Keep the original tie order within each answer group.
    out = set()
    for pattern in votes(slot):
        groups = {}
        for i in current:
            groups.setdefault(pattern[i],[]).append(i)
        out.add(tuple(tuple(v) for v in groups.values()))
    return out


@lru_cache(65536)
def plans(current,support,slots):
    """Each map has one five-bit output per truth. Zero leaves a branch empty."""
    if not slots or len(current)==1:
        return frozenset([sum((current[0]+1)<<(5*j) for j,t in enumerate(support) if t in current)])
    maps = set()
    for parts in cuts(slots[0],current):
        children = [plans(batch,support,slots[1:]) for batch in parts if any(t in batch for t in support)]
        maps.update(map(sum,product(*children)))
    return frozenset(maps)


def relative(t,d):
    key = ORDERS[t]
    return ORDERS.index(tuple(ORDERS[d][key.index(x)] for x in PORTS))


@lru_cache(128)
def arrays(leaders,support,slots):
    packed = plans(leaders,support,slots)
    physical = [[((v>>(5*i))&31)-1 for i in range(4)] for v in packed]
    check(all(0<=k<24 for row in physical for k in row),"incomplete map")
    return np.array([[relative(t,d) for t,d in zip(support,row,strict=True)] for row in physical])


def tradeoff(counts):
    # x is a distribution over outcomes. Its mass in each menu group is fixed.
    # y=x/D normalizes by changed mass D to make the share objective linear.
    options = tuple(counts)
    mass = np.array([counts[g] for g in options],float)
    mass /= mass.sum()
    columns = [(i,w,l) for i,g in enumerate(options) for w,l in g]
    labels = np.array([k[0] for k in columns])
    w,l = (np.array([k[j] for k in columns],float)/4 for j in (1,2))
    d = w+l
    blocks = (np.arange(len(options))[:,None]==labels).astype(float)
    cap = linprog(-d,A_ub=[4*l-w],b_ub=[0],A_eq=blocks,b_eq=mass)
    check(cap.success,"no feasible coverage bound")
    max_d = sum(mass[i]*max(d[labels==i]) for i in range(len(mass)))
    share = None
    if max_d>=.1-1e-12:
        system = np.block([[blocks,-mass[:,None]],[d[None,:],np.zeros((1,1))]])
        fit = linprog(np.r_[-w,0],A_eq=system,b_eq=np.r_[np.zeros(len(options)),1],
                      bounds=[(0,None)]*len(d)+[(1,10)])
        check(fit.success,"no feasible share bound")
        x = fit.x[:-1]/fit.x[-1]
        check(np.max(np.abs(blocks@x-mass))<1e-9 and d@x>=.1-1e-9,"invalid share witness")
        share = float((w@x)/(d@x))
    return dict(max_changed=float(max_d),max_changed_at_80=float(-cap.fun),
                max_win_share_at_10=share)


def check_panel(name,mounts,locked,values,leaders,budget):
    groups = Counter(tuple(sorted((int(w),int(z)) for w,z in zip(r[:,0],r[:,budget]))) for r in mounts)
    slots = tuple(tuple(sorted(m)) for m in replay.windows(1,name)[:2*budget])
    hist = {s:Counter() for s in values}
    best = Counter()
    exact = 0
    widths = {}
    for group,weight in groups.items():
        support,prior = zip(*group)
        ids = arrays(leaders,support,slots)
        check(np.any(np.all(ids==prior,axis=1)),"missing Guarded deployment")
        widths[support] = len(ids)
        exact += weight*int((ids==0).sum(axis=1).max())
        for s,scores in values.items():
            gaps = scores[ids]-scores[list(prior)]
            outcomes = np.stack([(gaps>0).sum(1),(gaps<0).sum(1)],axis=1)
            hist[s][tuple(sorted(set(map(tuple,outcomes.tolist()))))] += weight
            best[s] += weight*int(scores[ids].sum(1).max())
    check(exact==locked["max_exact"],"different exact ceiling")
    results = {}
    for s,options in hist.items():
        item = locked["suites"][s]
        bound = item["bound"]
        expected = {tuple(map(tuple,v["possible"])):v["menus"] for v in bound["patterns"]}
        check(dict(options)==expected and best[s]==item["scores"]["relaxed"],"different maps or regret")
        point = tradeoff(options)
        ratio = Fraction(*bound["ratio"])
        check(abs(float(ratio)-point["max_changed_at_80"])<1e-10,"different share constraint limit")
        results[s] = point
    return dict(supports=len(widths),distinct_maps=sum(widths.values()),groups=len(groups),
                max_exact=exact,tradeoff=results)


def verify(run,ceiling,placements):
    meta = read(ceiling)
    stamp = digest(run/"receipt.json")
    check(meta["receipt"]==stamp and meta["placements"]==digest(placements),"different campaign")
    check(read(run/"receipt.json")["sha256"]["scores.json.gz"]==digest(run/"scores.json.gz"),
          "changed scores")
    data = np.frombuffer(gzip.decompress(placements.read_bytes()),np.uint8).reshape(-1,6,4,9)
    scores = read(run/"scores.json.gz")
    values = {s:np.array([sum(row[c]["complete"] for c in family) for row in scores],np.int64)
              for s,family in SUITES.items()}
    leaders = ordering()
    result = {}
    for p,rows in zip(SCHEDULES,data.transpose(1,0,2,3),strict=True):
        result[p] = {str(b):check_panel(p,rows,meta["panels"][p][str(b)],values,leaders,b)
                     for b in (1,2)}
        print("Matched all opportunity bounds for",p,flush=True)
    return dict(analysis="relaxed",checker=digest(Path(__file__)),receipt=stamp,ceiling=digest(ceiling),
                placements=digest(placements),panels=result)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    for key in ("run","ceiling","placements","out"):
        parser.add_argument("--"+key,type=Path,required=True)
    args = parser.parse_args()
    data = verify(args.run,args.ceiling,args.placements)
    save_audit(args.out,args.run,data)
