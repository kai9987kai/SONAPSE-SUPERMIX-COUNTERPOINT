"""Summarize every predeclared crossover contrast and isolate the effect of the checks."""
from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from tools.audit_pooled import BUYERS, ORDER, PANELS, ROOT, SUITES, check, digest, read, registration
from tools.pooled_statistics import draws, outcomes, percentile
from tools.report_sentinel import csv_bytes

SELECTORS = ("targeted","pooled","standard","mean","balanced")
PEERS = ("guarded","local")


def transition_table(original,checked):
    """Rows and columns in win, tie, loss order. Positive means more complete pairs."""
    check(original.shape==checked.shape and original.ndim==1,"one outcome per device")
    a,b = (1-np.sign(x).astype(np.int64) for x in (original,checked))
    counts = np.bincount(3*a+b,minlength=9).reshape(3,3)
    return counts


def transition(programs,off,on,reps,indices):
    a,z = indices
    n = len(programs)
    left,right = programs[:,a],programs[:,z]
    gaps = [scores[left]-scores[right] for scores in (off,on)]
    diff = gaps[1]-gaps[0]
    movement = transition_table(*gaps)
    lost,base_lost = ((off[ids]-on[ids]) for ids in (left,right))
    check(min(lost.min(),base_lost.min())>=0 and np.array_equal(base_lost-lost,diff),
          "incorrect paired inspection penalty")
    check(off[0]==on[0] and off[0]>0,"unmatched denominators")
    m = int(off[0])
    draws_on,draws_off = reps
    sampled = np.sort((draws_on[:,a]-draws_on[:,z])-(draws_off[:,a]-draws_off[:,z]))
    lo,hi = (percentile(sampled,q)/(m*n) for q in (25,975))
    return dict(without=float(gaps[0].mean()/m),with_checks=float(gaps[1].mean()/m),
                effect=float(diff.mean()/m),low=lo,high=hi,
                buyer_penalty=float(lost.mean()/m),peer_penalty=float(base_lost.mean()/m),
                different_programs=int((left!=right).sum()),improved_gap=int((diff>0).sum()),
                unchanged_gap=int((diff==0).sum()),reduced_gap=int((diff<0).sum()),
                movement=movement.tolist())


def verify_margins(effect,without,checked):
    counts = np.array(effect["movement"],np.int64)
    for axis,label,row in ((1,"without",without),(0,"with_checks",checked)):
        check(counts.sum(axis).tolist()==[row[k] for k in ("wins","ties","losses")]
              and effect[label]==row["gain"],"margins disagree with registered comparison")


def accuracy_rows(result):
    rows = []
    for name in ORDER:
        for p in PANELS:
            for b in ("1","2"):
                data = result[name]["panels"][p][b]
                for buyer in BUYERS:
                    rows.append(dict(suite=name,panel=p,budget=b,buyer=buyer,
                                     complete=data["accuracy"][buyer]))
    return rows


def comparisons(result):
    rows = []
    for name in ORDER:
        suite = result[name]
        for panel in PANELS:
            for b in ("1","2"):
                data = suite["panels"][panel][b]["contrasts"]
                for key,r in data.items():
                    buyer,peer = key.split("-")
                    cells = r["by_cell"]
                    rows.append(dict(suite=name,panel=panel,budget=b,buyer=buyer,peer=peer,
                        focal=buyer==suite["focus"],complete=r["targeted"],baseline=r["baseline"],
                        gain=r["gain"],low=r["crossed95"][0],high=r["crossed95"][1],
                        worst_family=min(cells,key=cells.get),min_gain=min(cells.values()),
                        wins=r["wins"],ties=r["ties"],losses=r["losses"],extra_exact=r["extra_exact"],
                        lost_exact=r["lost_exact"],**r["gate"],failed=r["failed"]))
    return rows


def effects(cfg,ids,observations,result):
    samples,profiles,groups = draws(cfg,ids,observations)
    totals = {name:sum(observations[k].sum(0) for k in cells) for name,cells in SUITES.items()}
    rows = []
    for i in range(2):
        on,off = ORDER[i],ORDER[i+2]
        for j,p in enumerate(PANELS):
            for k in range(2):
                deployed = ids[:,j,k]
                reps = (samples[:,i,j,k],samples[:,i+2,j,k])
                def row(s):
                    return result[s]["panels"][p][str(k+1)]["contrasts"]
                for a in SELECTORS:
                    for z in PEERS:
                        ix = BUYERS.index(a),BUYERS.index(z)
                        eff = transition(deployed,totals[off],totals[on],reps,ix)
                        key = a+"-"+z
                        verify_margins(eff,row(off)[key],row(on)[key])
                        rows.append(dict(original=off,inspected=on,panel=p,budget=k+1,buyer=a,
                                         peer=z,**eff))
    return rows,profiles,groups


def csv_effects(rows):
    flat = []
    for row in rows:
        data = dict(row)
        movement = data.pop("movement")
        for i,x in enumerate(("win","tie","loss")):
            for j,y in enumerate(("win","tie","loss")):
                data[x+"_to_"+y] = movement[i][j]
        flat.append(data)
    return csv_bytes(flat)


def web_doc(run,cfg,ids,result,report):
    # Program IDs are scored in a common canonical coordinate system. Do
    # not include a private device wiring or expose it to any planner.
    scores = read(run/"scores.json.gz")
    values = {k:[row["complete"] for row in scores[k]] for k in scores}
    rows = {}
    for s in ORDER:
        suite = result[s]
        rows[s] = {}
        for p in PANELS:
            for b in ("1","2"):
                block = suite["panels"][p][b]["contrasts"]
                key = p+b
                rows[s][key] = {name:data for name,data in block.items()
                                if name.split("-")[0] in SELECTORS and name.split("-")[1] in PEERS}
    return dict(format="counterpoint.paired.viewer.v1",receipt=report["receipt"],first=cfg["first"],
                seeds=cfg["seeds"],perFamily=cfg["pairs_per_family"],draws=cfg["draws"],
                buyers=list(BUYERS),panels=list(PANELS),peers=list(PEERS),options=list(SELECTORS),
                cells={k:list(v) for k,v in SUITES.items()},scores=values,decisions=report["decisions"],
                contrasts=rows,effects=report["effects"],ids=b64encode(ids.tobytes()).decode("ascii"))


def outputs(run):
    cfg,ids,dev = registration(run)
    result = read(run/"results.json")
    observed = outcomes(run,cfg["pairs_per_family"])
    rows,profiles,groups = effects(cfg,ids,observed,result)
    checks = comparisons(result)
    report = dict(format="counterpoint.paired.effects.v1",receipt=digest(run/"receipt.json"),
                  mode="development" if dev else "locked",decisions=read(run/"decisions.json"),
                  plan=digest(ROOT/"docs/pooled-diagnostics.md"),tool=digest(Path(__file__)),
                  analysis=digest(ROOT/"tools/pooled_statistics.py"),draws=cfg["draws"],profiles=profiles,
                  job_profiles=groups,comparisons=len(checks),effects=rows)
    files = {"accuracy.csv":csv_bytes(accuracy_rows(result)),"comparisons.csv":csv_bytes(checks),
             "effects.csv":csv_effects(rows)}
    data = web_doc(run,cfg,ids,result,report)
    viewer = ("globalThis.PairedStudy = "+json.dumps(data,separators=(",",":"),allow_nan=False)+";\n").encode()
    report["viewer"] = sha256(viewer).hexdigest()
    report["files"] = {name:sha256(buf).hexdigest() for name,buf in files.items()}
    files["effects.json"] = (json.dumps(report,indent=2,allow_nan=False)+"\n").encode()
    return files,viewer


def publish(run,folder,demo,verify=False):
    for parent in (demo,folder):
        check(not parent.resolve().is_relative_to(run.resolve()),"protect study archive")
    files,viewer = outputs(run)
    assets = {folder/name:data for name,data in files.items()}
    assets[demo/"paired-data.js"] = viewer
    for p,raw in assets.items():
        if verify or p.exists():
            check(p.read_bytes()==raw,"missing or different export "+str(p))
        else:
            p.parent.mkdir(exist_ok=True,parents=True)
            with p.open("xb") as f:
                f.write(raw)
        print(p,len(raw),digest(p),flush=True)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    for name in ("run","out","demo"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    publish(args.run,args.out,args.demo,args.verify)
