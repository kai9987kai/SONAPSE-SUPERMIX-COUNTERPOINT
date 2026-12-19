"""Export two fitted V3 programs, their paid questions and one real case for the lab."""
import argparse
import csv
import gzip
from pathlib import Path

import numpy as np

from challenge import domain
from counterpoint.io import digest, read, save, unpack, write
from frontier.campaign import check, programs
from frontier.cohort import CELLS


def export(run, out, seed, budget, peer, cell, pair):
    if out.resolve().is_relative_to(run.resolve()) or (out.exists() and any(out.iterdir())):
        raise ValueError("choose an empty output directory outside the campaign")
    check(run)
    header = read(run/"start.json")
    cfg = header["config"]
    if header["mode"]!="locked" or cfg["version"]!=3:
        raise ValueError("export requires a locked v3 campaign")
    if (seed not in cfg["seeds"] or budget not in cfg["budgets"] or peer not in cfg["arms"]
            or peer == "targeted" or cell not in CELLS or not 1 <= pair <= cfg["locked"]["n"]):
        raise ValueError("invalid model or case")
    folder = run/str(seed)
    number = CELLS.index(cell)*cfg["locked"]["n"] + pair
    group = unpack(run/"locked.json.gz")[number-1]
    if (group["cell"],group["index"]) != (cell,pair-1):
        raise ValueError("wrong case order")
    records = np.frombuffer(gzip.decompress((folder/"cases.gz").read_bytes()), dtype=np.int8)
    records = records.reshape(len(cfg["budgets"]),len(cfg["arms"]),-1,2,2)
    codes = programs(run,cfg,seed)[str(budget)]
    tables = {"reference": list((run/"reference.cpt").read_bytes())}
    tick = len(group["words"][0])-1
    for method in ("targeted",peer):
        tables[method] = list(codes[method])
        errors = records[cfg["budgets"].index(budget),cfg["arms"].index(method),number-1,:,1]
        tick = min([tick]+[int(x) for x in errors if x >= 0])
    payload = dict(format="counterpoint.live.v3",receipt=digest(run/"receipt.json"),
                   seed=str(seed),budget=str(budget),peer=peer,number=number,stream=0,
                   words=group["words"],tick=tick,tables=tables)
    log = unpack(folder/"labels.json.gz")
    save(out/"pair.json",payload)
    for method in ("targeted",peer):
        write(out/(method+".cpt"),codes[method])
    with (out/"questions.csv").open("w",encoding="utf-8",newline="") as file:
        writer = csv.writer(file,lineterminator="\n")
        writer.writerow(["method","label_call","phase","input_ticks","input","terminal_answer"])
        for method in ("targeted",peer):
            labels = log["common"] + log["arms"][method]["labels"][:2*budget]
            for i,(word,y) in enumerate(labels,1):
                writer.writerow([method,i,"common" if i<=153 else "replay",len(word),
                                 " ".join(domain.EVENTS[x] for x in word),domain.ACTIONS[y]])
    return payload


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,default=Path("runs/v3"))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seed",type=int,default=10001)
    p.add_argument("--budget",type=int,default=16)
    p.add_argument("--peer",default="predictive")
    p.add_argument("--cell",choices=CELLS,default="chain")
    p.add_argument("--pair",type=int,default=1,help="one-based pair number within the cell")
    args = p.parse_args()
    result = export(**vars(args))
    print(f"Exported pair {result['number']} at tick {result['tick']+1} to {args.out}")
