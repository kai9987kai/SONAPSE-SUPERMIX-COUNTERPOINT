"""Build the V8 browser assets from a sealed campaign."""
from argparse import ArgumentParser
from functools import lru_cache
from base64 import b64encode
from pathlib import Path

from challenge import domain
from counterpoint.io import read, unpack, write
from apex.cohort import CELLS, PRIMARY
from apex.replay import layouts, schedule
from tools.publish_local_v7 import Leaders as PriorLeaders
from tools.apex_export import Cases, marked, offers
from tools.publish_local_v2 import js


class Leaders(PriorLeaders):
    """V7 predictor ordering with an independent public-layout overlay."""

    def __init__(self):
        super().__init__()
        self.order = [tuple(key[i] for i in (4,5,6,8)) for key in self.keys]

    def supported(self,panel,layout):
        if not layout:
            if panel in ("ring","tile","paired","stress"):
                raise ValueError("missing public layout")
            return (1<<24)-1
        choices = layouts(panel,tuple(layout))
        result = sum(1<<self.order.index(key) for key in choices)
        if result.bit_count()!=4:
            raise ValueError("unexpected public support")
        return result

    def screen(self,panel,seed,log):
        mask = (1<<24)-1
        for q,(_,y) in zip(schedule(seed,panel)[1],log["common"][72:],strict=True):
            mask &= self.masks[q][y-1]
        return mask


def examples(cases,panel):
    # Repeated controller pairs should cost only one search. Each seed keeps
    # its own link and the lab restores the program bytes from the registry.
    first = lru_cache(None)(cases.reversal)
    index,library = {},{}
    for s in cases.models[panel]:
        index[s] = {}
        for b in map(str,cases.cfg["focal"]):
            index[s][b] = {}
            ids = cases.ids(panel,s,b,"myopic")
            if ids[0]==ids[1]:
                continue
            for direction in ("win","loss"):
                i = first(ids,direction)
                if i is None:
                    continue
                cell = cases.groups[i]["cell"]
                key = f"{cell}-{s}-{b}-{direction}"
                record = cases.pair(panel,s,b,"myopic",i)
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
               for idx in cases.ids(p,s,b,"myopic"))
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
    leaders = Leaders()
    responses = {}
    initial = {p:{} for p in cfg["panels"]}
    layouts_by_seed = {p:{} for p in cfg["panels"]}
    plausible = {p:{} for p in cfg["panels"]}
    menus = {}
    choices = {p:{} for p in cfg["panels"]}

    def tokens(record,log):
        ids = []
        for (word,y),coord in zip(record["labels"],record["order"],strict=True):
            text,_,_ = marked(word,coord,log["bindings"])
            key = (text,domain.ACTIONS[y])
            token = vocabulary.setdefault(key,len(vocabulary))
            mask = leaders.masks[tuple(coord)][y-1]
            if responses.setdefault(token,mask)!=mask:
                raise ValueError("ambiguous question key")
            ids.append(token)
        return ids

    for seed in cfg["seeds"]:
        logs = unpack(run/str(seed)/"labels.json.gz")
        for p,log in logs.items():
            probes[p][seed] = {a:tokens(v,log) for a,v in log["arms"].items()}
            start = initial[p][seed] = leaders.screen(p,seed,log)
            actual = leaders.keys.index(tuple(log["bindings"]))
            layouts_by_seed[p][seed] = log["layout"]
            mask = plausible[p][seed] = leaders.supported(p,log["layout"])
            if p!="stress" and not mask & (1<<actual):
                raise ValueError("binding outside the public layout")
            if mask & (1<<actual):
                for b in cfg["focal"]:
                    row = cases.models[p][str(seed)][str(b)]
                    if row["targeted"]!=row["myopic"] and not exact[row["targeted"]]:
                        raise ValueError("unsupported deployment change")
            for arm,path in probes[p][seed].items():
                survivors = start
                for tick,token in enumerate(path,1):
                    survivors &= responses[token]
                    if not survivors & (1<<actual):
                        raise ValueError("true assignment eliminated")
                    if tick in (2,4,8,16):
                        idx = cases.models[p][str(seed)][str(tick//2)][arm]
                        if exact[idx] != ((survivors & -survivors)==(1<<actual)):
                            raise ValueError("leader disagrees with deployed controller")
            bindings[p][seed] = [domain.EVENTS[k] for k in log["bindings"]]
            sizes = offers(p,seed,log["arms"])
            choices[p][seed] = {a:menus.setdefault(tuple(v),len(menus)) for a,v in sizes.items()}
            if "remaining" in log["arms"]["targeted"]:
                paths = {a:v["remaining"] for a,v in log["arms"].items()}
                if any(len(path)!=1+2*max(cfg["budgets"]) for path in paths.values()):
                    raise ValueError("invalid candidate trace")
                remaining[p][seed] = paths
    tables = [b64encode(raw).decode("ascii") for raw in [*cases.tables,cases.reference]]
    results,lab = {},{}
    for panel,spec in cfg["panels"].items():
        index,archived = examples(cases,panel)
        meta = dict(version=8,panel=panel,primary=cfg["primary"],seeds=cfg["seeds"],
                    budgets=cfg["budgets"],arms=spec["arms"],receipt=cases.receipt,
                    models=cases.models[panel])
        results[panel] = dict(meta,cells=CELLS,n=cases.size,common=spec["common"],
                              choices=choices[panel],initial=initial[panel],
                              layout=layouts_by_seed[panel],plausible=plausible[panel],
                              description=spec.get("description",""),bindings=bindings[panel],
                              selection=selection[panel]["winner"],contrast=contrast[panel],
                              decision=decision[panel],probes=probes[panel],remaining=remaining[panel],examples=index)
        lab[panel] = dict(meta,reference=len(tables)-1,archived=archived,
                          events=domain.EVENTS,actions=domain.ACTIONS)
        print(panel,len(archived),"archived comparisons")
    write(demo/"apex-data.js",js("CP_APEX",dict(panels=results,
          families=PRIMARY,leaders=[[domain.EVENTS[k[i]] for i in (4,5,6,8)] for k in leaders.keys],
          responses=list(responses.values()),menus=list(menus),vocabulary=list(vocabulary),scores=scores,exact=exact)))
    write(demo/"apex-models.js",js("CP_MODELS_V8",dict(panels=lab,tables=tables)))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v8"))
    parser.add_argument("--demo",type=Path,default=Path("demo"))
    args = parser.parse_args()
    bundle(args.run,args.demo)
