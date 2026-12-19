"""Export two fitted V4 programs, their paid questions and one real case for the lab."""
import argparse
import csv
import gzip
from pathlib import Path

import numpy as np

from challenge import domain
from counterpoint.io import digest, read, save, unpack, write
from frontier.campaign import check, programs
from focus.cohort import CELLS


def export(run, out, seed, budget, peer, cell, pair, find=None):
    if out.resolve().is_relative_to(run.resolve()) or (out.exists() and any(out.iterdir())):
        raise ValueError("choose an empty output directory outside the campaign")
    check(run)
    header = read(run/"start.json")
    cfg = header["config"]
    if header["mode"]!="locked" or cfg["version"]!=4:
        raise ValueError("export requires a locked v4 campaign")
    payload = archived(run,cfg,seed,budget,peer,cell,pair,find)
    write_files(out,payload,unpack(run/str(seed)/"labels.json.gz"))
    return payload


def archived(run, cfg, seed, budget, peer, cell, pair=1, find=None, groups=None):
    """Read a pair from a previously checked V4 run."""
    if (seed not in cfg["seeds"] or budget not in cfg["budgets"] or peer not in cfg["arms"]
            or peer == "targeted" or cell not in CELLS or not 1 <= pair <= cfg["locked"]["n"]):
        raise ValueError("invalid model or case")
    folder = run/str(seed)
    records = np.frombuffer(gzip.decompress((folder/"cases.gz").read_bytes()), dtype=np.int8)
    records = records.reshape(len(cfg["budgets"]),len(cfg["arms"]),-1,2,2)
    size = cfg["locked"]["n"]
    start = CELLS.index(cell)*size
    if find:
        if find not in ("win","loss"):
            raise ValueError("expected win or loss")
        wins = (records[cfg["budgets"].index(budget),:,start:start+size,:,1] == -1).all(2)
        diffs = wins[0].astype(int) - wins[cfg["arms"].index(peer)]
        candidates = np.flatnonzero(diffs == (1 if find == "win" else -1))
        if not len(candidates):
            raise ValueError(f"no Targeted {find} against {peer} in {cell} for seed {seed} at {budget}")
        pair = 1 + int(candidates[0])
    number = start + pair
    group = (groups if groups is not None else unpack(run/"locked.json.gz"))[number-1]
    if (group["cell"],group["index"]) != (cell,pair-1):
        raise ValueError("wrong case order")
    codes = programs(run,cfg,seed)[str(budget)]
    tables = {"reference": list((run/"reference.cpt").read_bytes())}
    tick = len(group["words"][0])-1
    for method in ("targeted",peer):
        tables[method] = list(codes[method])
        errors = records[cfg["budgets"].index(budget),cfg["arms"].index(method),number-1,:,1]
        tick = min([tick]+[int(x) for x in errors if x >= 0])
    payload = dict(format="counterpoint.live.v4",receipt=digest(run/"receipt.json"),
                   seed=str(seed),budget=str(budget),peer=peer,number=number,stream=0,
                   words=group["words"],tick=tick,tables=tables)
    return payload


def write_files(out, payload, log):
    peer,budget = payload["peer"],int(payload["budget"])
    save(out/"pair.json",payload)
    for method in ("targeted",peer):
        write(out/(method+".cpt"),bytes(payload["tables"][method]))
    with (out/"questions.csv").open("w",encoding="utf-8",newline="") as file:
        writer = csv.writer(file,lineterminator="\n")
        writer.writerow(["method","label_call","phase","input_ticks","input","terminal_answer"])
        for method in ("targeted",peer):
            labels = log["common"] + log["arms"][method]["labels"][:2*budget]
            for i,(word,y) in enumerate(labels,1):
                writer.writerow([method,i,"common" if i<=len(log["common"]) else "replay",len(word),
                                 " ".join(domain.EVENTS[x] for x in word),domain.ACTIONS[y]])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,default=Path("runs/v4"))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seed",type=int,default=20001)
    p.add_argument("--budget",type=int,default=4)
    p.add_argument("--peer",default="weighted")
    p.add_argument("--cell",choices=CELLS,default="relay")
    choice = p.add_mutually_exclusive_group()
    choice.add_argument("--pair",type=int,default=1,help="one-based pair number within the cell")
    choice.add_argument("--find",choices=("win","loss"),help="first complete-pair reversal in this family")
    args = p.parse_args()
    result = export(**vars(args))
    print(f"Exported pair {result['number']} at tick {result['tick']+1} to {args.out}")
