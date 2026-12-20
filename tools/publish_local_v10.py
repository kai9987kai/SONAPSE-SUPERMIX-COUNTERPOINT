"""Build the V10 browser assets from a sealed campaign."""
from argparse import ArgumentParser
from functools import lru_cache
from base64 import b64encode
from pathlib import Path

from challenge import domain
from counterpoint.io import read, unpack, write
from balance.cohort import CELLS, PRIMARY, REPLICATION
from balance.replay import STRUCTURED, layouts, schedule
from tools.publish_local_v7 import Leaders as PriorLeaders
from tools.balance_export import Cases, marked, offers
from tools.publish_local_v2 import js
from tools.explain_balance import Plans


class Leaders(PriorLeaders):
    """V7 predictor ordering with an independent public-layout overlay."""

    def __init__(self):
        super().__init__()
        self.order = [tuple(key[i] for i in (4,5,6,8)) for key in self.keys]

    def supported(self,panel,layout):
        if not layout:
            if panel in STRUCTURED:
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


def examples(cases,panel,first,suite):
    # Repeated controller pairs should cost only one search. Each seed keeps
    # its own link and the lab restores the program bytes from the registry.
    index,library = {},{}
    for s in cases.models[panel]:
        index[s] = {}
        for b in map(str,cases.cfg["focal"]):
            index[s][b] = {}
            ids = cases.ids(panel,s,b,"local")
            if ids[0]==ids[1]:
                continue
            for direction in ("win","loss"):
                i = first(ids,direction,suite)
                if i is None:
                    continue
                cell = cases.groups[i]["cell"]
                key = f"{cell}-{s}-{b}-{direction}"
                record = cases.pair(panel,s,b,"local",i)
                del record["tables"]
                library[key] = record
                index[s][b][direction] = dict(key=key,cell=cell,number=i+1,tick=record["tick"])
    return index,library


def bundle(run,demo):
    if demo.resolve().is_relative_to(run.resolve()):
        raise ValueError("keep browser assets outside the campaign")
    cases = Cases(run)
    cfg = cases.cfg
    # Identical controllers cannot yield a one-sided win. Decompress only
    # case rows needed to find actual differences at the focal budgets.
    comparisons = (cases.ids(p,s,b,"local") for p in cfg["panels"]
                   for s in cfg["seeds"] for b in cfg["focal"])
    cases.load(idx for pair in comparisons if pair[0]!=pair[1] for idx in pair)
    scores = unpack(run/"scores.json.gz")
    for entry in scores:
        for cell,r in entry.items():
            entry[cell] = {k:r[k] for k in ("complete","successes","groups")}
    exact = [not r["witness"] for r in read(run/"products.json")]
    selection = read(run/"selection.json")
    def summary(prefix):
        records = read(run/(prefix+"contrast.json"))
        for by_budget in records.values():
            for peers in by_budget.values():
                for record in peers.values():
                    # Reconstruct these two arrays from table counts and original
                    # seed order on load. Check every value against the archive.
                    del record["per_seed"],record["leave_one_out"]
        return records,read(run/(prefix+"decision.json"))
    contrast,decision = summary("")
    older,gate = summary("replication-")
    # Store a trajectory once even if many controls, windows and seeds buy it.
    traces = {p:{} for p in cfg["panels"]}
    trajectories = {}
    bindings = {p:{} for p in cfg["panels"]}
    vocabulary = {}
    leaders = Leaders()
    planner = Plans()
    bank = read(run/"practice.json")
    if planner.predictor.receipt!=bank or any(planner.predictor.keys[bit]!=leaders.keys[i]
                                                for bit,i in planner.index.items()):
        raise ValueError("planner dictionary mismatch")
    plans,by_plan = {},{p:{} for p in cfg["panels"]}
    responses = {}
    initial = {p:{} for p in cfg["panels"]}
    layouts_by_seed = {p:{} for p in cfg["panels"]}
    plausible = {p:{} for p in cfg["panels"]}
    menus = {}
    choices = {p:{} for p in cfg["panels"]}

    @lru_cache(None)
    def token(word,y,coord):
        # The marked input is independent of the device binding. The cache
        # key includes both the recorded word and the scheduled coordinate.
        text,_,_ = marked(word,coord,range(len(domain.EVENTS)))
        key = (text,domain.ACTIONS[y])
        idx = vocabulary.setdefault(key,len(vocabulary))
        mask = leaders.masks[coord][y-1]
        if responses.setdefault(idx,mask)!=mask:
            raise ValueError("ambiguous question key")
        return idx

    def tokens(record):
        return [token(tuple(word),y,tuple(coord)) for (word,y),coord in
                zip(record["labels"],record["order"],strict=True)]

    for seed in cfg["seeds"]:
        logs = unpack(run/str(seed)/"labels.json.gz")
        for p,log in logs.items():
            probes = {a:tokens(v) for a,v in log["arms"].items()}
            start = initial[p][seed] = leaders.screen(p,seed,log)
            actual = leaders.keys.index(tuple(log["bindings"]))
            layouts_by_seed[p][seed] = log["layout"]
            mask = plausible[p][seed] = leaders.supported(p,log["layout"])
            forecasts = {}
            if log["layout"]:
                plan = planner.plan(seed,p)
                by_plan[p][seed] = plans.setdefault(plan,len(plans))
                for t,x,a,y,b,_,_ in plan[1]:
                    if t==actual:
                        forecasts = {("local",2):x,("targeted",2):a,("local",4):y,("targeted",4):b}
                if bool(forecasts)!=bool(mask & (1<<actual)):
                    raise ValueError("incorrect planned support")
            if p!="stress" and not mask & (1<<actual):
                raise ValueError("binding outside the public layout")
            if mask & (1<<actual):
                for b in cfg["focal"]:
                    row = cases.models[p][str(seed)][str(b)]
                    if exact[row["local"]] and not exact[row["targeted"]]:
                        raise ValueError("lost an exact Local controller on a supported device")
                    if not log["layout"] and row["targeted"]!=row["local"]:
                        raise ValueError("different deployments without a diagram")
            traces[p][seed] = {}
            for arm,path in probes.items():
                counts = log["arms"][arm]["remaining"]
                if len(counts)!=1+len(path) or len(path)!=2*max(cfg["budgets"]):
                    raise ValueError("invalid candidate trace")
                traces[p][seed][arm] = trajectories.setdefault((tuple(path),tuple(counts)),len(trajectories))
                survivors = start
                for tick,idx_token in enumerate(path,1):
                    survivors &= responses[idx_token]
                    if not survivors & (1<<actual):
                        raise ValueError("true assignment eliminated")
                    if (arm,tick) in forecasts:
                        if (survivors & -survivors)!=1<<forecasts[arm,tick]:
                            raise ValueError("paid branch differs from the public plan")
                    if tick in (2,4,8,16):
                        idx = cases.models[p][str(seed)][str(tick//2)][arm]
                        if exact[idx] != ((survivors & -survivors)==(1<<actual)):
                            raise ValueError("leader disagrees with deployed controller")
            bindings[p][seed] = [domain.EVENTS[k] for k in log["bindings"]]
            sizes = offers(p,seed,log["arms"])
            choices[p][seed] = {a:menus.setdefault(tuple(v),len(menus)) for a,v in sizes.items()}
    tables = [b64encode(raw).decode("ascii") for raw in [*cases.tables,cases.reference]]
    results,lab,replication = {},{},{}
    first = lru_cache(None)(cases.reversal)
    for panel,spec in cfg["panels"].items():
        index,archived = examples(cases,panel,first,"primary")
        second,also = examples(cases,panel,first,"replication")
        archived.update(also)
        replication[panel] = dict(examples=second,contrast=older[panel],decision=gate[panel])
        meta = dict(version=10,panel=panel,primary=cfg["primary"],seeds=cfg["seeds"],
                    budgets=cfg["budgets"],arms=spec["arms"],receipt=cases.receipt,
                    models=cases.models[panel])
        results[panel] = dict(meta,cells=CELLS,n=cases.size,common=spec["common"],
                              choices=choices[panel],initial=initial[panel],
                              layout=layouts_by_seed[panel],plausible=plausible[panel],plans=by_plan[panel],
                              description=spec.get("description",""),bindings=bindings[panel],
                              selection=selection[panel]["winner"],contrast=contrast[panel],
                              decision=decision[panel],traces=traces[panel],examples=index)
        lab[panel] = dict(meta,reference=len(tables)-1,archived=archived,
                          events=domain.EVENTS,actions=domain.ACTIONS)
        print(panel,len(archived),"archived comparisons")
    # Release the held-out words and per-table answers before JSON encoding.
    cases.groups.clear()
    cases.records.clear()
    write(demo/"balance-data.js",js("CP_BALANCE",dict(panels=results,
          families=PRIMARY,prior=REPLICATION,replication=replication,
          practice=bank,plans=list(plans),trajectories=list(trajectories),
          leaders=[[domain.EVENTS[k[i]] for i in (4,5,6,8)] for k in leaders.keys],
          responses=list(responses.values()),menus=list(menus),vocabulary=list(vocabulary),scores=scores,exact=exact)))
    write(demo/"balance-models.js",js("CP_MODELS_V10",dict(panels=lab,tables=tables)))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v10"))
    parser.add_argument("--demo",type=Path,default=Path("demo"))
    args = parser.parse_args()
    bundle(args.run,args.demo)
