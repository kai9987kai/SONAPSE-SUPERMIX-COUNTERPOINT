"""Export one archived V11 case, purchased questions and both 476-byte controllers.

Examples and test subjects are described in docs/v11-viewer.md. This reads only
the receipt-listed files needed for the selection. Use sentinel verify for a
full run check. Pair and ordinal are one-based. The Live tick is zero-based.
"""
import argparse
import csv
import gzip
from itertools import islice
from pathlib import Path

import numpy as np

from challenge import domain
from counterpoint.io import digest, read, save, unpack, write
from sentinel.replay import windows, schedule
from tools.audit_sentinel import ARMS, BUDGETS, COMMON, SUITES, CELLS, check, shard_names
from tools.horizon_export import marked
from tools.sentinel_inputs import groups
from tools.verify_v2 import decode


OUTCOMES = ("win", "loss", "tie", "both", "neither", "any")


def locate(path, development, ids, suite, outcome, ordinal, number=None):
    """Stream only the contributing shards. Tie includes clean ties and dual failures."""
    if ordinal < 1 or (number is not None and (ordinal != 1 or number < 1)):
        raise ValueError("Choose a positive ordinal or a positive global pair number")
    families = SUITES.get(suite, CELLS if suite == "all" else (suite,))
    base = 0
    for name, columns, n in shard_names(development):
        offset = base
        base += len(columns)*n
        if not set(columns).intersection(families) or number and not offset < number <= base:
            continue
        records = gzip.decompress(path(f"cases/{name}.bin.gz").read_bytes())
        result = np.frombuffer(records, "<u2").reshape(24, len(columns)*n, 2, 2)[list(ids)]
        x,y = (result[:,:,:,1] == 65535).all(2)
        keep = np.repeat([c in families for c in columns], n)
        keep &= dict(win=x & ~y, loss=y & ~x, both=x & y, neither=~x & ~y,
                     tie=x == y, any=True)[outcome]
        if number is None:
            places = np.flatnonzero(keep)
            if ordinal > len(places):
                ordinal -= len(places)
                continue
            pos = int(places[ordinal-1])
        else:
            pos = number-offset-1
            if not keep[pos]:
                break
        row = next(islice(groups(path(f"inputs/{name}.json.gz")), pos, pos+1))
        check(row["cell"] == columns[pos//n], "wrong family")
        return row, offset+pos+1, name, result[:,pos]
    raise ValueError("No matching pair at this position. Try --outcome any or another seed.")


def evaluate(model, words):
    table = decode(model)
    for word in words:
        state = 0
        values = []
        for event in word:
            state, action = table[state][event]
            values.append((state, action))
        yield values


def transcript(panel, seed, budget, log, methods):
    common = [None]*72 + list(schedule(seed,panel)[1])
    check(len(common) == len(log["common"]), "invalid number of setup questions")
    menu = [set(group) for group in windows(seed,panel)]
    yield ["method","answer_number","phase","input_ticks","annotated_input",
           "terminal_answer","device_tick","canonical_binding","eligible_questions",
           "state","command","probe","remaining"]
    for method in methods:
        record = log["arms"][method]
        paid = budget*2
        labels = log["common"] + record["labels"][:paid]
        coords = common + record["order"][:paid]
        used = set()
        for i, ((word,answer),coord) in enumerate(zip(labels,coords,strict=True)):
            j = i-len(common)
            phase = "setup" if j < 0 else "replay"
            if j >= 0:
                allowed = menu[j]-used
                check(tuple(coord) in allowed,"question unavailable or already purchased")
                used.add(tuple(coord))
                count = len(allowed)
            else:
                count = ""
            details = (marked(word,coord,log["bindings"]) if coord is not None else
                       [" ".join(domain.EVENTS[e] for e in word),"",""])
            coordinate = (coord[0],domain.EVENTS[coord[1]],coord[2]) if coord else ("","","")
            remaining = record["remaining"][j+1] if j >= -1 else ""
            yield [method,i+1,phase,len(word),details[0],domain.ACTIONS[answer],
                   *details[1:],count,*coordinate,remaining]


def trace(models, words, archived):
    labels = list(models)
    traces = [list(evaluate(model,words)) for model in models.values()]
    reference = traces[-1]
    first = []
    for outputs, saved in zip(traces[:-1], archived, strict=True):
        failures = []
        for seq, target, pair in zip(outputs,reference,saved,strict=True):
            wrong = next((i for i, (a,b) in enumerate(zip(seq,target,strict=True))
                          if a[1] != b[1]),65535)
            check([seq[-1][1],wrong] == pair.tolist(),"replay disagrees with case archive")
            if wrong != 65535:
                failures.append(wrong)
        first.append(min(failures) if failures else None)
    rows = [["history","tick","event",*(name+"_"+field for name in labels
                                         for field in ("state","action","correct"))]]
    for j,word in enumerate(words):
        for i,x in enumerate(word):
            row = ["AB"[j],i+1,domain.EVENTS[x]]
            for t in traces:
                state,action = t[j][i]
                row.extend([state,domain.ACTIONS[action],int(action == reference[j][i][1])])
            rows.append(row)
    return first,rows


def extract(run, out, seed, panel="pulse", budget=1, peer="guarded", suite="long",
            workload=None, outcome="any", ordinal=1, number=None):
    if out.exists() or out.resolve().is_relative_to(run.resolve()):
        raise ValueError("Use a new directory outside the sealed run")
    registration = read(run/"receipt.json")["sha256"]

    def path(name):
        p = run/name
        check(registration[name] == digest(p),"receipt disagreement for "+name)
        return p

    start = read(path("start.json"))
    config = start["config"]
    check(config["version"] == 11 and seed in config["seeds"],"unknown V11 seed")
    if workload is None:
        workload = "standard" if suite in ("double","single",*SUITES["double"],*SUITES["single"]) else "inspected"
    focus = "standard" if workload == "standard" else "targeted"
    if peer == "inspected":
        peer = "targeted"
    if peer == focus or peer not in ARMS or workload not in ("standard","inspected"):
        raise ValueError("Choose a different comparison arm or workload")
    methods = [focus,peer]
    slot = config["seeds"].index(seed), tuple(COMMON).index(panel), BUDGETS.index(budget)
    controller = np.fromfile(path("ids.bin"),np.uint8).reshape(-1,len(COMMON),4,len(ARMS))[slot]
    codes = [int(controller[ARMS.index(k)]) for k in methods]
    source = path("tables.bin").read_bytes()
    models = {k:source[a*476:(a+1)*476] for k,a in zip(methods,codes,strict=True)}
    models["reference"] = path("reference.cpt").read_bytes()
    row,idx,name,archived = locate(path,start["mode"] == "development",codes,suite,outcome,ordinal,number)
    first,steps = trace(models,row["words"],archived)
    live_peer = "inspected" if peer == "targeted" else peer
    tick = min((f for f in first if f is not None),default=len(row["words"][0])-1)
    payload = dict(format="counterpoint.live.v11",workload=workload,panel=panel,seed=str(seed),
                   budget=str(budget),peer=live_peer,receipt=digest(run/"receipt.json"),stream=0,
                   tick=tick,number=idx,words=row["words"],tables={
                       "targeted":list(models[focus]),live_peer:list(models[peer]),
                       "reference":list(models["reference"])})
    info = unpack(path(f"seeds/{seed}.json.gz"))
    log = info["logs"][panel]
    purchases = list(transcript(panel,seed,budget,log,methods))
    costs = {k:info["costs"][panel][str(budget)][k] for k in methods}
    for k,cost in costs.items():
        sub = [x for x in purchases[1:] if x[0] == k]
        check(len(sub) == cost["labels"] and sum(x[3] for x in sub) == cost["ticks"],"label cost")
    detail = dict(mode=start["mode"],receipt=payload["receipt"],panel=panel,seed=seed,budget=budget,
                  workload=workload,candidate=focus,peer=peer,programs=dict(zip(methods,codes)),
                  pair=idx,shard=name,family=row["cell"],index=row["index"],ticks=len(row["words"][0]),
                  first_error_tick={k:t+1 if t is not None else None for k,t in zip(methods,first)},
                  public_ports=[domain.EVENTS[e] for e in log["layout"]],costs=costs,
                  live=f"live.html?workload={workload}#v11={seed},{budget},{live_peer},{panel}")
    out.mkdir(parents=True,exist_ok=False)
    for k,blob in models.items():
        write(out/(k+".cpt"),blob)
    for filename,rows in (("questions.csv",purchases),("trace.csv",steps)):
        with (out/filename).open("w",encoding="utf-8",newline="") as f:
            csv.writer(f,lineterminator="\n").writerows(rows)
    save(out/"pair.json",payload)
    detail["sha256"] = {file.name:digest(file) for file in sorted(out.iterdir())}
    save(out/"inspection.json",detail)
    return detail


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v11"))
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--seed",type=int,required=True)
    parser.add_argument("--panel",choices=COMMON,default="pulse")
    parser.add_argument("--budget",type=int,choices=BUDGETS,default=1)
    parser.add_argument("--workload",choices=("inspected","standard"))
    parser.add_argument("--peer",choices=(*ARMS,"inspected"),default="guarded")
    parser.add_argument("--suite",choices=(*SUITES,*CELLS,"all"),default="long")
    parser.add_argument("--outcome",choices=OUTCOMES,default="any")
    position = parser.add_mutually_exclusive_group()
    position.add_argument("--ordinal",type=int,default=1,help="Position among matching pairs, starting at 1")
    position.add_argument("--number",type=int,help="Absolute V11 pair number as shown in Live")
    args = parser.parse_args()
    try:
        result = extract(**vars(args))
    except (KeyError,ValueError,AssertionError) as exc:
        parser.error(str(exc))
    print(result["mode"],result["family"],result["pair"],result["ticks"],"ticks")
    print("First error",result["first_error_tick"])
    print("Open",result["live"],"and import",args.out/"pair.json")
