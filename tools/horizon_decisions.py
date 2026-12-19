"""Enumerate the leading Cold assignments for one fixed question ordering.

Every hypothetical answer is predicted by one surviving program. Only after
simulation do we identify and check the path taken in the experiment.
"""
import argparse
from itertools import permutations
from pathlib import Path

import numpy as np

from challenge import learn
from challenge.domain import EVENTS, ACTIONS
from counterpoint.export import encode
from counterpoint.io import digest, read, unpack, write
from frontier.campaign import check, require
from horizon import replay
from horizon.campaign import translate
from tools.horizon_export import marked
from tools.publish_local_v2 import js

SLOTS = (4,5,6,8)
ARMS = ("targeted","entropy")


def identify(rules, row, sig):
    """Interpret each modal assignment by effects on the signature grid."""
    x = np.array(sig)
    def label(k):
        y = rules[k]
        if np.array_equal(x,y):
            return "IDLE"
        if np.array_equal(x[:,:2],y[:,:2]):
            require(len(set(y[:,2])) == 1, "unexpected control operation")
            return "CANCEL" if y[0,2]==x[0,2] else "ARM"
        on = x[:,2] != x[0,2]
        require(np.array_equal(y[on,:2],x[on,:2][:,::-1]) and
                np.array_equal(y[~on],x[~on]) and np.all(y[:,2]==x[0,2]),"unknown update")
        return "SWAP"
    return [label(row[e]) for e in SLOTS]


def simulate(seed, anchors):
    require(len(anchors)==72,"expected setup readings only")
    setup = {tuple(w):y for w,y in anchors}
    sig = tuple(tuple(setup[p+q] for q in learn.PROBES) for p in learn.ACCESS)
    actions = [(a,b,setup[p+(11,)]) for (a,b,_),p in zip(sig,learn.ACCESS)]
    rules,programs,_,top,_ = replay.library(sig,False)
    rows = []
    ids = {}
    for i,index in enumerate(top,1):
        assignment = programs[index]
        table = learn.compile_rows(sig,actions,replay.compile_prediction(rules,assignment))
        ids[encode(table)] = i
        rows.append(dict(id=i,bindings=identify(rules,assignment,sig)))
    expected = set(permutations(EVENTS[k] for k in SLOTS))
    require(len(ids)==len(rows)==24 and {tuple(r["bindings"]) for r in rows}==expected,
            "modal support changed")
    paths = {}
    for row,index in zip(rows,top):
        assignment = programs[index]
        def reply(coord):
            s,e,j = coord
            return int(rules[assignment[e],s,j])
        trained,log = replay.fit(setup.__getitem__,reply,seed,(1,2),"cold",ARMS)
        require(log["common"]==anchors,"anchor trace changed")
        for arm in ARMS:
            trace = log["arms"][arm]
            questions = [[marked(w,q,list(range(9)))[0], ACTIONS[y]]
                         for q,(w,y) in zip(trace["order"],trace["labels"],strict=True)]
            hypothesis = [ids[encode(trained[b][arm])] for b in (1,2)]
            row[arm] = dict(inferred=hypothesis,remaining=trace["remaining"],questions=questions)
        paths[row["id"]] = trained,log
    return rows,paths


def build(run, seed):
    check(run)
    start = read(run/"start.json")
    require(start["config"]["version"]==6 and seed in start["config"]["seeds"], "unknown seed")
    record = unpack(run/str(seed)/"labels.json.gz")["cold"]
    rows,paths = simulate(seed,record["common"])
    key = record["bindings"]
    actual, = (row["id"] for row in rows if row["bindings"]==[EVENTS[key[k]] for k in SLOTS])
    trained,log = paths[actual]
    ids = read(run/"ids.json")["cold"][str(seed)]
    data = (run/"tables.bin").read_bytes()
    for arm in ARMS:
        for field,v in log["arms"][arm].items():
            require(v==record["arms"][arm][field][:len(v)],"archived path differs")
        for b in (1,2):
            model = encode(translate(trained[b][arm],key))
            offset = ids[str(b)][arm]*len(model)
            require(data[offset:offset+len(model)]==model,"archived deployment differs")
    return dict(seed=seed,panel="cold",receipt=digest(run/"receipt.json"),actual=actual,rows=rows)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,default=Path("runs/v6"))
    p.add_argument("--seed",type=int,default=40001)
    p.add_argument("--demo",type=Path,default=Path("demo"))
    args = p.parse_args()
    if args.demo.resolve().is_relative_to(args.run.resolve()):
        p.error("keep the explorer separate from the experiment")
    result = build(args.run,args.seed)
    write(args.demo/"decision-data.js",js("CP_DECISIONS",result))
    print("Recorded assignment",result["actual"])
    for a in ARMS:
        print(a,[sum(r[a]["inferred"][i]==r["id"] for r in result["rows"]) for i in (0,1)])
