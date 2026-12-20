"""Feed only the archived V11 answers back to the original V9 and V10 selectors."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from balance import replay as balanced
from delta import replay as guarded
from challenge.learn import probe_word
from counterpoint.export import encode
from horizon.campaign import translate
from tools.audit_sentinel import ARMS,BUDGETS,COMMON,registration,read,check,digest,save_audit

FOCAL = ("pulse","blackout")


@lru_cache(1024)
def normalized(rows,key):
    return encode(translate([list(line) for line in rows],key))


@lru_cache(1)
def registry(run):
    raw = (run/"tables.bin").read_bytes()
    return {raw[i:i+476]:i//476 for i in range(0,len(raw),476)}


def original(selector,renamed,panel,seed,log,arms):
    """An altered question must fail before the archived answer can be returned."""
    ordered = [log["arms"][renamed.get(a,a)] for a in arms]
    calls = iter(log["common"]+[item for arm in ordered for item in arm["labels"]])

    def retrieve(word):
        row = next(calls,None)
        check(row is not None and row[0]==list(word),"different or extra question")
        return row[1]

    def device(q):
        s,e,j = q
        return retrieve(probe_word((s,e),j))

    tables,rebuilt = selector.fit(retrieve,device,seed,BUDGETS,panel,arms)
    check(next(calls,None) is None and rebuilt["common"]==log["common"] and
          rebuilt["layout"]==log["layout"],"missing answer or changed setup")
    key = tuple(log["bindings"])
    for arm,expected in zip(arms,ordered,strict=True):
        check(rebuilt["arms"][arm]==expected,"different actions or survivor counts")
        for b in BUDGETS:
            data = normalized(tuple(map(tuple,tables[b][arm])),key)
            yield renamed.get(arm,arm),b,data


def reconstruct(job):
    run,seed = job
    info = read(run/f"seeds/{seed}.json.gz")
    check(info["seed"]==seed,"wrong checkpoint")
    lookup = registry(run)
    observed = bytearray()
    for panel in balanced.COMMON:
        trials = [(balanced,{"targeted":"balanced"},balanced.ARMS)]
        if panel in FOCAL:
            trials.append((guarded,{"targeted":"guarded"},("targeted","local")))
        for selector,names,arms in trials:
            for _,_,table in original(selector,names,panel,seed,info["logs"][panel],arms):
                observed.append(lookup[table])
    return bytes(observed)


def audit(run,workers):
    cfg,ids,_ = registration(run)
    check(list(cfg["panels"])[:15]==list(balanced.COMMON) and len(balanced.ARMS)==7,
          "earlier condition missing")
    expected = []
    for p in balanced.COMMON:
        labels = ["balanced" if a=="targeted" else a for a in balanced.ARMS]
        if p in FOCAL:
            labels.extend(("guarded","local"))
        for label in labels:
            for b in BUDGETS:
                expected.append((tuple(COMMON).index(p),BUDGETS.index(b),ARMS.index(label)))
    target = ids[:,*zip(*expected)]
    check(target.shape==(len(ids),len(expected)),"unmatched assignments")
    details = sha256()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = ((run,s) for s in cfg["seeds"])
        for i,data in enumerate(pool.map(reconstruct,jobs,chunksize=8)):
            check(data==target[i].tobytes(),f"changed earlier deployment for seed {cfg['seeds'][i]}")
            details.update(data)
            if not (i+1)%256:
                print("Matched prior selectors",i+1,"of",len(ids),"seeds",flush=True)
    return dict(format="counterpoint-v11-continuity",mode=read(run/"start.json")["mode"],
                checker=digest(Path(__file__)),receipt=digest(run/"receipt.json"),
                seeds=len(ids),budgets=list(BUDGETS),table_ids=details.hexdigest(),
                earlier=dict(v10=dict(source=digest(Path(balanced.__file__)),
                        panels=list(balanced.COMMON),arms=list(balanced.ARMS),
                        deployments=len(ids)*len(BUDGETS)*len(balanced.ARMS)*len(balanced.COMMON)),
                    v9=dict(source=digest(Path(guarded.__file__)),panels=list(FOCAL),
                        arms=["targeted","local"],deployments=len(ids)*len(BUDGETS)*2*len(FOCAL))),
                deployed=int(target.size),purchased_questions=int(target.size)*4)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--workers",type=int,choices=range(1,5),default=2)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    start = perf_counter()
    result = audit(args.run.resolve(),args.workers)
    save_audit(args.out,args.run,result)
    print(result["deployed"],"byte-identical controllers in",round(perf_counter()-start,2),"s")
