"""Build the V6 browser assets from a sealed campaign."""
from argparse import ArgumentParser
from functools import lru_cache
from base64 import b64encode
from pathlib import Path

from challenge import domain
from counterpoint.io import read, unpack, write
from horizon.cohort import CELLS, PRIMARY
from tools.horizon_export import Cases, DEVICE_PANELS, marked
from tools.publish_local_v2 import js


def examples(cases,panel):
    # Repeated controller pairs should cost only one search. Each seed keeps
    # its own link and the lab restores the program bytes from the registry.
    first = lru_cache(None)(cases.reversal)
    index,library = {},{}
    for s in cases.models[panel]:
        index[s] = {}
        for b in map(str,cases.cfg["focal"]):
            index[s][b] = {}
            ids = cases.ids(panel,s,b,"entropy")
            if ids[0]==ids[1]:
                continue
            for direction in ("win","loss"):
                i = first(ids,direction)
                if i is None:
                    continue
                cell = cases.groups[i]["cell"]
                key = f"{cell}-{s}-{b}-{direction}"
                record = cases.pair(panel,s,b,"entropy",i)
                del record["tables"]
                library[key] = record
                index[s][b][direction] = dict(key=key,cell=cell,number=i+1,tick=record["tick"])
    return index,library


def bundle(run,demo):
    if demo.resolve().is_relative_to(run.resolve()):
        raise ValueError("keep browser assets outside the campaign")
    cases = Cases(run)
    cfg = cases.cfg
    cases.load(idx for p in cfg["panels"] for s in cfg["seeds"] for b in cfg["focal"]
               for idx in cases.ids(p,s,b,"entropy"))
    scores = unpack(run/"scores.json.gz")
    for entry in scores:
        for cell,r in entry.items():
            entry[cell] = {k:r[k] for k in ("complete","successes","groups")}
    exact = [not r["witness"] for r in read(run/"products.json")]
    selection = read(run/"selection.json")
    contrast = read(run/"contrast.json")
    decision = read(run/"decision.json")
    probes = {p:{} for p in cfg["panels"]}
    remaining = {p:{} for p in cfg["panels"]}
    bindings = {p:{} for p in cfg["panels"]}
    vocabulary = {}

    def tokens(panel,record,log):
        ids = []
        for (word,y),coord in zip(record["labels"],record["order"],strict=True):
            if panel in DEVICE_PANELS:
                text,_,_ = marked(word,coord,log["bindings"])
            else:
                text = " ".join(domain.EVENTS[x] for x in word)
            key = (text,domain.ACTIONS[y])
            ids.append(vocabulary.setdefault(key,len(vocabulary)))
        return ids

    for seed in cfg["seeds"]:
        logs = unpack(run/str(seed)/"labels.json.gz")
        for p,log in logs.items():
            probes[p][seed] = {a:tokens(p,v,log) for a,v in log["arms"].items()}
            if p in DEVICE_PANELS:
                bindings[p][seed] = [domain.EVENTS[k] for k in log["bindings"]]
            if "remaining" in log["arms"]["targeted"]:
                paths = {a:v["remaining"] for a,v in log["arms"].items()}
                if any(len(path)!=1+2*max(cfg["budgets"]) for path in paths.values()):
                    raise ValueError("invalid candidate trace")
                remaining[p][seed] = paths
    tables = [b64encode(raw).decode("ascii") for raw in [*cases.tables,cases.reference]]
    results,lab = {},{}
    for panel,spec in cfg["panels"].items():
        index,archived = examples(cases,panel)
        meta = dict(version=6,panel=panel,primary=cfg["primary"],seeds=cfg["seeds"],
                    budgets=cfg["budgets"],arms=spec["arms"],receipt=cases.receipt,
                    models=cases.models[panel])
        results[panel] = dict(meta,cells=CELLS,n=cases.size,common=spec["common"],
                              description=spec.get("description",""),bindings=bindings[panel],
                              selection=selection[panel]["winner"],contrast=contrast[panel],
                              decision=decision[panel],probes=probes[panel],remaining=remaining[panel],examples=index)
        lab[panel] = dict(meta,reference=len(tables)-1,archived=archived,
                          events=domain.EVENTS,actions=domain.ACTIONS)
        print(panel,len(archived),"archived comparisons")
    write(demo/"horizon-data.js",js("CP_HORIZON",dict(panels=results,
          families=PRIMARY,vocabulary=list(vocabulary),scores=scores,exact=exact)))
    write(demo/"horizon-models.js",js("CP_MODELS_V6",dict(panels=lab,tables=tables)))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v6"))
    parser.add_argument("--demo",type=Path,default=Path("demo"))
    args = parser.parse_args()
    bundle(args.run,args.demo)
