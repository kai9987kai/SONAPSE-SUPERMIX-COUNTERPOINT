"""Generate compact, local V11 explorer files from the verified archive.

No uploading or external services. Shared controller vectors and paired
examples are interned across the entire campaign, including all seed links.
"""
import argparse
import csv
from base64 import b64encode
import gzip
from pathlib import Path
from time import perf_counter

import numpy as np

from challenge import domain
from challenge.learn import ACCESS,PROBES
from counterpoint.io import ROOT,write
from sentinel.storage import old_groups
from tools.audit_sentinel import (registration,read,digest,check,shard_names,ARMS,COMMON,
                                  SUITES,BUDGETS,CELLS)
from tools.publish_local_v2 import js


def base64(data):
    return b64encode(data).decode("ascii")


def dictionary(ids):
    rows = np.ascontiguousarray(ids).reshape(-1,40)
    unique,index = np.unique(rows.view("V40").ravel(),return_inverse=True)
    data = unique.view(np.uint8).reshape(-1,40)
    entries = index.ravel().astype("<u4")
    check(np.array_equal(data[entries],rows),"corrupt compact register")
    return dict(codes=base64(entries),registry=base64(data),profiles=len(unique))


def evidence(run,dev):
    """One example of each ordered one-sided win in each suite, whenever one exists."""
    saved = {}
    library = {}
    absolute = 0
    for name,columns,n in shard_names(dev):
        data = gzip.decompress((run/"cases"/(name+".bin.gz")).read_bytes())
        rows = np.frombuffer(data,"<u2").reshape(24,-1,2,2)
        passes = (rows[:,:,:,1]==65535).all(2)
        wanted = set()
        for k,family in enumerate(columns):
            suite = next((s for s,f in SUITES.items() if family in f),None)
            if suite is None:
                continue
            selections = saved.setdefault(suite,{})
            good = passes[:,k*n:k*n+n]
            for i in range(24):
                for j in range(24):
                    key = f"{i}-{j}"
                    if i==j or key in selections:
                        continue
                    one = good[i] & ~good[j]
                    if one.any():
                        r = int(one.argmax())+k*n
                        t = int(rows[j,r,:,1].min())
                        check(t!=65535 and passes[i,r],"example orientation")
                        selections[key] = [absolute+r+1,t]
                        wanted.add(r)
        if wanted:
            for j,item in enumerate(old_groups(run/"inputs"/(name+".json.gz"))):
                if j in wanted:
                    number = absolute+j+1
                    x,y = item["words"]
                    library[str(number)] = dict(cell=item["cell"],index=item["index"],shard=name,
                                                words=base64(bytes(x+y)))
                    wanted.remove(j)
                if not wanted:
                    break
            check(not wanted,"missing linked cases")
        absolute += len(columns)*n
    check(set(saved)==set(SUITES),"missing replay suite")
    return dict(examples=saved,histories=library)


def questions(run,cfg):
    """Bit-packed, independently compressed per-panel early purchase log.

    Each seed has one header with the initial survivor count and the public
    port order, followed by four purchases per arm. Each word places the
    coordinate in bits 0..8, answer in 9..10 and remaining count from bit 11.
    """
    log = np.zeros((len(COMMON),len(cfg["seeds"]),41),"<u4")
    for i,seed in enumerate(cfg["seeds"]):
        by = read(run/"seeds"/f"{seed}.json.gz")["logs"]
        for j,p in enumerate(COMMON):
            row = by[p]
            first = row["arms"]["targeted"]["remaining"][0]
            values = [first+sum(u<<(10+4*k) for k,u in enumerate(row["layout"]))]
            for name in ARMS:
                a = row["arms"][name]
                check(a["remaining"][0]==first,"different setup")
                for k,(s,e,q) in enumerate(a["order"][:4]):
                    y = a["labels"][k][1]
                    values.append(27*s+3*e+q+(y<<9)+(a["remaining"][k+1]<<11))
            log[j,i] = values
        if (i+1)%2048==0:
            print("Encoded",i+1,"question logs",flush=True)
    return {p:base64(gzip.compress(data.tobytes(),compresslevel=5,mtime=0))
            for p,data in zip(COMMON,log,strict=True)}


def summary(run,cfg,limits):
    panels = {}
    for suite,cells in SUITES.items():
        doc = read(run/(suite+"-contrast.json.gz"))
        decisions = read(run/(suite+"-decision.json"))
        for p,group in doc["panels"].items():
            for b,rows in group.items():
                for k,r in rows.items():
                    r["by_cell"] = {cell:r["by_cell"][cell] for cell in cells}
                    r["gate"] = decisions[p]["gates"][b][k]
                del decisions[p]["gates"][b]
            del decisions[p]["gates"]
        panels[suite] = dict(doc,decisions=decisions)
    prior = read(limits)
    check(prior["receipt"]==digest(run/"receipt.json"),"wrong bound receipt")
    for budgets in prior["panels"].values():
        for study in budgets.values():
            for result in study["suites"].values():
                del result["bound"]["patterns"]
    results = read(run/"scores.json.gz")
    scores = {c:[r[c]["complete"] for r in results] for c in CELLS}
    trials = read(run/"inputs.json")
    return dict(suites=panels,scores=scores,counts=trials["counts"],ticks=trials["ticks"],
                cases=trials["groups"],selected=read(run/"selection.json")["choices"],
                ceiling=prior["panels"],access=ACCESS,probes=PROBES,draws=cfg["bootstrap"],
                schedule={p:d.get("description","") for p,d in cfg["panels"].items()})


def replications(run,path):
    metadata = read(path)
    table = path.with_suffix(".csv")
    check(metadata["receipt"]==digest(run/"receipt.json") and metadata["table"]==digest(table),
          "replication checks belong to another run")
    rows = {}
    with table.open("r",encoding="utf8",newline="") as f:
        for r in csv.DictReader(f):
            key = "/".join(r[h] for h in ("suite","panel","budget","candidate","comparator"))
            item = {h:float(r[h]) for h in ("gain","bonferroni_lower","crossed_lower","crossed_upper")}
            item.update({h:int(r[h]) for h in ("wins","ties","losses","seeds","pairs")})
            item["passed"] = r["consistent"]=="True"
            rows.setdefault(key,{})[r["sample"]] = item
    check(len(rows)==32 and all(set(v)=={"first","second","full"} for v in rows.values()),
          "incomplete replication results")
    return dict(draws=metadata["replicates"],sets=metadata["sets"],rows=rows)


def components(run,path):
    """Same archived jobs with zero, one or both inspections retained."""
    doc = read(path)
    check(doc["receipt"]==digest(run/"receipt.json") and
          doc["checker"]==digest(ROOT/"tools/sentinel_parts.py"),"unmatched component replay")
    check(doc["columns"][1:4]==["no_checks","one_check","two_checks"],"wrong component order")
    official = read(run/"scores.json.gz")
    result = {}
    for s in ("long","short"):
        counts = []
        for cell in SUITES[s]:
            rows = np.array(doc["counts"][cell],dtype=np.int64)[:,1:4]
            check(rows.shape==(24,3) and (rows[:,2]>=0).all() and (np.diff(rows,axis=1)<=0).all()
                  and (rows<=official[0][cell]["groups"]).all() and (rows[0]==rows[0,2]).all()
                  and rows[:,2].tolist()==[r[cell]["complete"] for r in official],
                  "inconsistent component counts for "+cell)
            counts.append(rows)
        result[s] = sum(counts).tolist()
    return result


def bundle(run,demo,limits,replication=None,parts=None,frontier=None):
    check(not demo.resolve().is_relative_to(run.resolve()),"keep browser data outside the campaign")
    cfg,ids,_ = registration(run)
    stamp = dict(version=11,receipt=digest(run/"receipt.json"),mode=read(run/"start.json")["mode"])
    dev = stamp["mode"]=="development"
    raw = (run/"tables.bin").read_bytes()
    tables = [base64(raw[i:i+476]) for i in range(0,len(raw),476)]
    lab = dict(**stamp,panels={p:dict(arms=ARMS) for p in COMMON},
               first=cfg["seeds"][0],n=len(cfg["seeds"]),primary=1,budgets=BUDGETS,
               arms=ARMS,tables=tables,reference=base64((run/"reference.cpt").read_bytes()),
               events=domain.EVENTS,actions=domain.ACTIONS,**dictionary(ids),**evidence(run,dev))
    results = dict(**stamp,**summary(run,cfg,limits))
    if replication:
        results["replication"] = replications(run,replication)
    if parts:
        results["components"] = components(run,parts)
    if frontier:
        meta = read(frontier)
        check(meta["receipt"]==stamp["receipt"] and meta["ceiling"]==digest(limits),
              "frontier and ceiling use different inputs")
        for p,budgets in meta["panels"].items():
            for b,panel in budgets.items():
                for s,point in panel["tradeoff"].items():
                    bound = results["ceiling"][p][b]["suites"][s]["bound"]
                    check(abs(bound["expected_changed_ceiling"]-point["max_changed_at_80"])<1e-9,
                          "inconsistent conditional bound")
                    bound["max_win_share_at_10"] = point["max_win_share_at_10"]
    traces = dict(**stamp,logs=questions(run,cfg))
    entries = [("models","CP_MODELS_V11",lab),("data","CP_RESULTS_V11",results),
               ("traces","CP_TRACES_V11",traces)]
    for name,key,obj in entries:
        path = demo/f"sentinel-{name}.js"
        data = js(key,obj)
        if path.exists():
            check(path.read_bytes()==data,"choose a fresh directory for a changed study")
        else:
            write(path,data)
        print(path,len(data),digest(path),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("run","demo","limits"):
        parser.add_argument("--"+option,type=Path,required=True)
    parser.add_argument("--replication",type=Path,help="Optional replication.json and adjacent CSV")
    parser.add_argument("--parts",type=Path,help="Optional parts.json for the workload simulator")
    parser.add_argument("--frontier",type=Path,help="Optional reverse win-share bounds")
    args = parser.parse_args()
    start = perf_counter()
    bundle(args.run,args.demo,args.limits,args.replication,args.parts,args.frontier)
    print("Built local browser files in",round(perf_counter()-start,2),"s")
