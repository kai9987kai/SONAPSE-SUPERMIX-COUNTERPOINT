"""Descriptive comparison with V8 Targeted. Outside the registered V9 decisions."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from apex import replay as previous
from apex.campaign import bindings, translate
from challenge.learn import probe_word
from counterpoint.export import encode
from counterpoint.io import ROOT, read, unpack, digest
from delta.cohort import PRIMARY
from frontier.campaign import answer, check, require


def signature(record):
    raw = json.dumps(record, sort_keys=True, separators=(",",":")).encode()
    return sha256(raw).hexdigest()


def prior(seed, panel, budgets):
    """Use V8 alone on a V8 drawing, given the new seed, without reading outcomes."""
    key = bindings(seed,panel)
    def device(q):
        s,e,k = q
        return answer(probe_word((s,key[e]),k))
    models,log = previous.fit(answer,device,seed,budgets,panel,["targeted","local"])
    tables = [[sha256(encode(translate(rows[a],key))).hexdigest() for a in ("targeted","local")]
              for rows in models.values()]
    return [key,signature(log["arms"]["local"]),tables]


def capture(path):
    cfg = read(ROOT/"configs/delta-v9.json")
    start = perf_counter()
    with path.open("x",encoding="utf-8",newline="") as f:
        for i,seed in enumerate(cfg["seeds"],1):
            row = {p:prior(seed,p,cfg["budgets"]) for p in previous.STRUCTURED}
            f.write(json.dumps([seed,row],separators=(",",":"))+"\n")
            if i%512==0:
                print("Rebuilt",i,"V8 seeds",round(perf_counter()-start,1),flush=True)


def compare(path, run):
    check(run)
    header = read(run/"start.json")
    cfg = header["config"]
    require(cfg==read(ROOT/"configs/delta-v9.json") and header["mode"]=="locked","wrong run")
    ids = read(run/"ids.json")
    totals = [sum(row[c]["complete"] for c in PRIMARY) for row in unpack(run/"scores.json.gz")]
    products = [int(not row["witness"]) for row in read(run/"products.json")]
    raw = (run/"tables.bin").read_bytes()
    lookup = {sha256(raw[i:i+476]).hexdigest():i//476 for i in range(0,len(raw),476)}
    rows = {(p,b):[] for p in previous.COMMON for b in cfg["budgets"]}
    with path.open(encoding="utf-8") as f:
        for seed,line in zip(cfg["seeds"],f,strict=True):
            s,stored = json.loads(line)
            require(s==seed and set(stored)==set(previous.STRUCTURED),"incorrect V8 seed or panel")
            logs = unpack(run/str(seed)/"labels.json.gz")
            for p in previous.COMMON:
                if p in stored:
                    key,local,tables = stored[p]
                    require(key==logs[p]["bindings"] and local==signature(logs[p]["arms"]["local"]),
                            f"{s}/{p} Local answers changed")
                for i,b in enumerate(cfg["budgets"]):
                    new = ids[p][str(s)][str(b)]
                    if p in stored:
                        old,control = (lookup[x] for x in tables[i])
                        require(new["local"]==control,f"{s}/{p}/{b} Local program changed")
                    else:
                        # V9 delegates directly to V8 on the seven unstructured panels.
                        require(new["targeted"]==new["myopic"]==new["local"],"different fallback")
                        old = new["myopic"]
                    rows[p,b].append((old,new["targeted"]))
    for (p,b),pairs in rows.items():
        gains = [totals[y]-totals[x] for x,y in pairs]
        denom = len(pairs)*len(PRIMARY)*cfg["locked"]["n"]
        yield (p,b,"replayed" if p in previous.STRUCTURED else "delegated",len(pairs),
               sum(x==y for x,y in pairs),sum(totals[x] for x,y in pairs)/denom,
               sum(totals[y] for x,y in pairs)/denom,sum(gains)/denom,
               sum(v>0 for v in gains),gains.count(0),sum(v<0 for v in gains),
               sum(products[x] for x,y in pairs),sum(products[y] for x,y in pairs))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path,required=True,help="New path for capture, saved cache for comparison")
    parser.add_argument("--out",type=Path,help="Write the comparison, omitting this captures V8 predictions")
    args = parser.parse_args()
    for file,sha in read(ROOT/"configs/freeze-v8.json")["files"].items():
        require(digest(ROOT/file)==sha,"historical source changed")
    for p in (args.cache,args.out):
        if p:
            require(not p.resolve().is_relative_to(ROOT/"runs"),"keep files outside campaigns")
            p.parent.mkdir(exist_ok=True,parents=True)
    if args.out:
        result = list(compare(args.cache,ROOT/"runs/v9"))
        with args.out.open("x",encoding="utf-8",newline="") as f:
            writer = csv.writer(f,lineterminator="\n")
            writer.writerow(["panel","budget","source","seeds","identical","v8_targeted","v9_targeted",
                             "gain","wins","ties","losses","v8_exact","v9_exact"])
            writer.writerows(result)
        print("Compared",len(result),"settings with V8. Cache SHA-256",digest(args.cache))
    else:
        capture(args.cache)
