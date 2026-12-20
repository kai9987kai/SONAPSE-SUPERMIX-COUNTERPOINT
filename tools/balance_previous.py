"""Descriptive control versus control comparison on the same sealed outcomes.

The registered checks compare V10 Targeted to Local. This diagnostic asks
whether the older V9 selector, stored as Guarded, would also have passed on
the very same devices. No new training, task input generation or selection.
"""
from argparse import ArgumentParser
import csv
import gzip
from io import StringIO
from pathlib import Path

import numpy as np

from balance import stats
from balance.cohort import CELLS, PRIMARY, REPLICATION
from counterpoint.io import ROOT, digest, read, unpack, write


def case_flags(run,n,scores):
    flags = []
    with gzip.open(run/"cases.gz","rb") as stream:
        for row in scores:
            raw = stream.read(4*len(CELLS)*n)
            data = np.frombuffer(raw,np.uint8).reshape(len(CELLS),n,2,2)
            clean = (data[:,:,:,1]==255).all(2)
            if clean.sum(1).tolist()!=[row[c]["complete"] for c in CELLS]:
                raise ValueError("clean counts disagree with score table")
            flags.append(np.packbits(clean))
        if stream.read(1):
            raise ValueError("trailing cases")
    return np.asarray(flags)


def compare(run,out):
    if out.resolve().is_relative_to(run.resolve()):
        raise ValueError("keep the report outside the run")
    sealed = read(run/"receipt.json")["sha256"]
    for name in ("start.json","ids.json","cases.gz","scores.json.gz","contrast.json",
                 "replication-contrast.json","decision.json","replication-decision.json"):
        if digest(run/name)!=sealed[name]:
            raise ValueError("changed input "+name)
    header = read(run/"start.json")
    cfg = header["config"]
    if header["mode"]!="locked" or cfg["version"]!=10:
        raise ValueError("expected a locked V10 run")
    for source in ("balance/stats.py","frontier/stats.py","pinpoint/stats.py"):
        if digest(ROOT/source)!=header["files"][source]:
            raise ValueError("statistics source has changed")
    n = cfg["locked"]["n"]
    scores = unpack(run/"scores.json.gz")
    flags = case_flags(run,n,scores)
    cells = np.repeat(np.array(CELLS),n)
    ids = read(run/"ids.json")
    methods = {(p,str(b),a):np.array([panel[str(seed)][str(b)][a] for seed in cfg["seeds"]])
               for p,panel in ids.items() for b in cfg["focal"] for a in ("guarded","local")}
    del ids
    rows = []
    for suite,prefix,families in (("two-jobs","",PRIMARY),("replication","replication-",REPLICATION)):
        saved = read(run/(prefix+"contrast.json"))
        gate = read(run/(prefix+"decision.json"))
        for p,panel in saved.items():
            for b in map(str,cfg["focal"]):
                g = stats.compare(flags,methods[p,b,"guarded"],methods[p,b,"local"],cells,
                                  cfg["bootstrap"],cfg["bootstrap_seed"],families,scores)
                a,h = panel[b]["local"],panel[b]["guarded"]
                # Equal family sizes are powers of two in V10. All differences
                # below are exact binary fractions, including per-seed gains.
                if (g["targeted"]!=h["baseline"] or g["baseline"]!=a["baseline"]
                        or g["gain"]!=a["gain"]-h["gain"]
                        or any(g["by_cell"][c]!=a["by_cell"][c]-h["by_cell"][c] for c in CELLS)
                        or any(x!=y-z for x,y,z in zip(g["per_seed"],a["per_seed"],h["per_seed"],strict=True))):
                    raise ValueError("inconsistent control scores")
                rule = stats.gate(g,families)
                row = dict(suite=suite,panel=p,budget=b,guarded=g["targeted"],local=g["baseline"],
                           guarded_gain=g["gain"],crossed025=g["crossed95"][0],crossed975=g["crossed95"][1],
                           wins=g["wins"],ties=g["ties"],losses=g["losses"],**rule,
                           nonpositive_families=" ".join(c for c in families if g["by_cell"][c]<=0),
                           v10_gain=a["gain"],v10_consistent=gate[p]["gates"][b]["local"]["consistent"])
                rows.append(row)
                if p in ("pulse","blackout"):
                    print(suite,p,b,f'{100*g["gain"]:+.3f}',g["wins"],g["ties"],g["losses"],
                          rule["consistent"],row["nonpositive_families"],flush=True)
        del saved
    raw = StringIO()
    writer = csv.DictWriter(raw,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    write(out,raw.getvalue().encode("utf-8"))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v10"))
    parser.add_argument("--out",type=Path,default=Path("build/v10-guarded.csv"))
    args = parser.parse_args()
    compare(args.run,args.out)
