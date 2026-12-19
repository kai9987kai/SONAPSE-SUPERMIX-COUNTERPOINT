"""Build the V5 browser assets from a sealed two-panel campaign."""
from argparse import ArgumentParser
from base64 import b64encode
from pathlib import Path

from challenge import domain
from counterpoint.io import read, unpack, write
from pinpoint.cohort import CELLS
from tools.pinpoint_export import Cases
from tools.publish_local_v2 import js


def examples(cases,panel):
    index,library = {},{}
    for s,models in cases.models[panel].items():
        index[s] = {}
        for b in map(str,cases.cfg["focal"]):
            index[s][b] = {}
            ids = cases.ids(panel,s,b,"matched")
            if ids[0]==ids[1]:
                continue
            for direction in ("win","loss"):
                i = cases.reversal(ids,direction)
                if i is None:
                    continue
                cell = cases.groups[i]["cell"]
                key = f"{cell}-{s}-{b}-{direction}"
                record = cases.pair(panel,s,b,"matched",i)
                library[key] = record
                index[s][b][direction] = dict(key=key,cell=cell,number=i+1,tick=record["tick"])
    return index,library


def bundle(run,demo):
    if demo.resolve().is_relative_to(run.resolve()):
        raise ValueError("keep browser assets outside the campaign")
    cases = Cases(run)
    cfg = cases.cfg
    cases.load(idx for p in cfg["panels"] for s in cfg["seeds"] for b in cfg["focal"]
               for idx in cases.ids(p,s,b,"matched"))
    scores = unpack(run/"scores.json.gz")
    for entry in scores:
        for cell,r in entry.items():
            entry[cell] = {k:r[k] for k in ("complete","successes","groups")}
    exact = [not r["witness"] for r in read(run/"products.json")]
    selection = read(run/"selection.json")
    contrast = read(run/"contrast.json")
    decision = read(run/"decision.json")
    probes = {p:{} for p in cfg["panels"]}
    for seed in cfg["seeds"]:
        logs = unpack(run/str(seed)/"labels.json.gz")
        for p,log in logs.items():
            probes[p][seed] = {a:[[" ".join(domain.EVENTS[x] for x in word),domain.ACTIONS[y]]
                                  for word,y in v["labels"]] for a,v in log["arms"].items()}
    tables = [b64encode(raw).decode("ascii") for raw in [*cases.tables,cases.reference]]
    results,lab = {},{}
    for panel,spec in cfg["panels"].items():
        index,archived = examples(cases,panel)
        meta = dict(version=5,panel=panel,primary=cfg["primary"],seeds=cfg["seeds"],
                    budgets=cfg["budgets"],arms=spec["arms"],receipt=cases.receipt,
                    models=cases.models[panel])
        results[panel] = dict(meta,cells=CELLS,n=cases.size,scores=scores,exact=exact,
                              selection=selection[panel]["winner"],contrast=contrast[panel],
                              decision=decision[panel],probes=probes[panel],examples=index)
        lab[panel] = dict(meta,tables=tables,reference=len(tables)-1,archived=archived,
                          events=domain.EVENTS,actions=domain.ACTIONS)
        print(panel,len(archived),"archived comparisons")
    write(demo/"pinpoint-data.js",js("CP_PINPOINT",results))
    write(demo/"pinpoint-models.js",js("CP_MODELS_V5",lab))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v5"))
    parser.add_argument("--demo",type=Path,default=Path("demo"))
    args = parser.parse_args()
    bundle(args.run,args.demo)
