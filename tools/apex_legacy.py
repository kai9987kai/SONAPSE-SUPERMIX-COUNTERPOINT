"""Descriptive V7 comparison, run only after both studies are sealed.

This check does not change a predictor or participate in any registered decision.
"""
import csv
from pathlib import Path

from apex.cohort import PRIMARY
from counterpoint.export import encode
from counterpoint.io import ROOT, read, unpack, digest
from frontier.campaign import answer, check, require
from prism import replay as prior
from prism.campaign import bindings, translate
from challenge.learn import probe_word


def legacy(run):
    check(run)
    cfg = read(run/"start.json")["config"]
    require(cfg["version"]==8 and (run/"receipt.json").exists(),"expected sealed V8")
    for f,sha in read(ROOT/"configs/freeze-v7.json")["files"].items():
        require(digest(ROOT/f)==sha, "historical implementation changed")
    scores = unpack(run/"scores.json.gz")
    totals = [sum(x[c]["complete"] for c in PRIMARY) for x in scores]
    raw = (run/"tables.bin").read_bytes()
    tables = {raw[i:i+476]:i//476 for i in range(0,len(raw),476)}
    ids = read(run/"ids.json")
    rows = {(p,b):[] for p in prior.COMMON for b in cfg["budgets"]}
    for j,seed in enumerate(cfg["seeds"],1):
        for p in prior.COMMON:
            key = bindings(seed,p)
            def device(q):
                s,e,k = q
                return answer(probe_word((s,key[e]),k))
            models,_ = prior.fit(answer,device,seed,cfg["budgets"],p,["targeted"])
            for b,group in models.items():
                earlier = tables[encode(translate(group["targeted"],key))]
                current = ids[p][str(seed)][str(b)]
                require(current["targeted"]==current["myopic"],"different fallback")
                later = current["targeted"]
                rows[p,b].append((earlier,later))
        if j%512==0:
            print("Checked",j,"prior-policy seeds",flush=True)
    for (p,b),pairs in rows.items():
        counts = [totals[y]-totals[x] for x,y in pairs]
        denom = len(pairs)*len(PRIMARY)*cfg["locked"]["n"]
        yield (p,b,len(pairs),sum(x==y for x,y in pairs),
               sum(totals[x] for x,y in pairs)/denom,sum(totals[y] for x,y in pairs)/denom,
               sum(counts)/denom,sum(v>0 for v in counts),counts.count(0),sum(v<0 for v in counts))


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=ROOT/"build/v8-legacy.csv")
    out = parser.parse_args().out.resolve()
    require(not out.is_relative_to(ROOT/"runs"),"use a separate output file")
    records = list(legacy(ROOT/"runs/v8"))
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("x",encoding="utf-8",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["panel","budget","seeds","identical","v7_targeted","v8_targeted",
                         "gain","wins","ties","losses"])
        writer.writerows(records)
