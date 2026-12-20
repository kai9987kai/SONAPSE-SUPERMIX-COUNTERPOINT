"""Counterfactual replays on every public mounting. No draws of private bindings.

The stored array consists of byte-sized indices [seed,schedule,orientation,9].
Read each row as the physical wiring index and four pairs of relative controller
indices. Method order is Guarded, inspected Targeted, Standard, Local.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import gzip
from pathlib import Path
from time import perf_counter

import numpy as np

from tools import audit_apex as apex
from tools.sentinel_wiring import balance,Predictor,SCHEDULED,EXTRA
from tools.audit_v2 import check, read

POLICIES = ("guarded","targeted","standard","local")
FIRST,COUNT = 401001,16384


def public(seed,panel):
    """The drawing and measurement times are known before any answers."""
    base = EXTRA.get(panel,panel)
    order = balance.layout(seed,base)
    return tuple(balance.possibilities(base,order))


def deck(seed):
    menu = apex.v7.shuffled(seed,())
    flag = tuple(q for q in menu if q[0]>=9 and q[2]==2)
    reads = tuple(q for q in menu if q[2]<2)
    return menu,flag,reads


def window(panel,menu,flag,reads):
    if panel in ("blackout","eclipse","outage"):
        return menu,menu,reads,reads
    return menu,flag,menu,flag


@lru_cache(1)
def worker():
    model = Predictor()
    reference = model.wirings[tuple(range(9))]
    physical = {wire:model.relative[reference,t] for wire,t in model.wirings.items()}
    return model,physical


def follow(model,seed,support,guard,goal,menus,slots,windows):
    """Invert the catalogue and exercise all reachable answers, including ties."""
    active = [(model.all,set())]
    desired = {t:(a,b) for t,a,b in goal}
    for k in range(4):
        following = []
        for mask,used in active:
            if mask.bit_count()==1:
                following.append((mask,used))
                continue
            q = model.inspected(seed,mask,None,k,menus,slots,windows,used,support,guard,goal)
            check(q in windows[k] and q not in used,"invalid proposed question")
            for group in apex.split(mask,model.votes[q]):
                if group & support:
                    following.append((group,used|{q}))
        active = following
        if k%2:
            for group,used in active:
                for t in apex.flags(group & support):
                    check(desired[t][k//2]==(1<<model.choose(group)),"unreachable checkpoint")


def simulate(seed):
    model,physical = worker()
    windows = deck(seed)
    menus = tuple(model.menu(w) for w in windows)
    rows = bytearray()
    for panel in SCHEDULED:
        keys = public(seed,panel)
        support = sum(model.wirings[key] for key in keys)
        schedule = window(panel,*windows)
        options = window(panel,*menus)
        slots = tuple(tuple(sorted(m)) for m in options)
        local = model.deployments(seed,support,options,schedule)
        guarded = model.deployments(seed,support,options,schedule,local)
        promises = tuple(guarded.values())
        planned,_ = model.plan_for(seed,panel,slots,tuple(local.values()),promises)
        plans = dict(local=local,guarded=guarded)
        for method in ("targeted","standard"):
            path = planned[method]
            follow(model,seed,support,promises,path,options,slots,schedule)
            plans[method] = {r[0]:r for r in path}
        for key in keys:
            t = model.wirings[key]
            rows.append(physical[key])
            for method in POLICIES:
                for k in (1,2):
                    d = plans[method][t][k]
                    if method in ("targeted","standard"):
                        check(d==t or (guarded[t][k]!=t and local[t][k]!=t),"lost exact recovery")
                    rows.append(model.relative[t,d])
    return bytes(rows)


def make(out,dev,workers):
    seeds = range(27001,27257) if dev else range(FIRST,FIRST+COUNT)
    raw = bytearray()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,row in enumerate(pool.map(simulate,seeds,chunksize=32),1):
            check(len(row)==len(SCHEDULED)*4*9 and max(row)<24,"unrecognized code")
            raw.extend(row)
            if not i%512:
                print("Simulated",i,"public menus across all schedules",flush=True)
    if out.exists():
        check(gzip.decompress(out.read_bytes())==raw,"counterfactual mismatch")
    else:
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open("xb") as f:
            f.write(gzip.compress(raw,compresslevel=6,mtime=0))
    return len(seeds)


def checked(paths,run,ids):
    """Read the actual orientation only for the post-run consistency check."""
    from random import Random
    from tools.sentinel_wiring import COMMON,ARMS
    seeds = read(run/"start.json")["config"]["seeds"]
    check(seeds in (list(range(27001,27257)),list(range(FIRST,FIRST+COUNT))),"wrong seeds")
    data = np.frombuffer(gzip.decompress(paths.read_bytes()),np.uint8).reshape(len(seeds),6,4,9)
    check(data.max()<24,"bad placement array")
    z = np.array([Random(s+310513).choice(range(4)) for s in seeds])
    deployed = data[np.arange(len(seeds)),:,z,1:].reshape(len(seeds),6,4,2)
    for i,p in enumerate(SCHEDULED):
        for k,m in enumerate(POLICIES):
            check(np.array_equal(deployed[:,i,k],ids[:,list(COMMON).index(p),:2,ARMS.index(m)]),
                  f"{p}/{m} installed branch mismatch")
    return data


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev",action="store_true")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--workers",type=int,choices=range(1,5),default=2)
    args = parser.parse_args()
    started = perf_counter()
    n = make(args.out,args.dev,args.workers)
    print("Verified",n*6*4*4*2,"hypothetical deployments in",round(perf_counter()-started,2),"s")
