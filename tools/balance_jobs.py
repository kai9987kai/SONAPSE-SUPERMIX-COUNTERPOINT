"""Measure the extra failures caused by prepending a job on these exact test inputs.

This is a descriptive comparison. It cannot affect the controller, comparator,
case selection, or registered decision.
"""
from argparse import ArgumentParser
import csv
import gzip
from io import StringIO
from pathlib import Path

import numpy as np

from balance.cohort import PRIMARY, CELLS, segments
from counterpoint.export import decode
from counterpoint.io import digest, read, unpack, write
from frontier.cohort import Batch


def jobs(run,out):
    if out.resolve().is_relative_to(run.resolve()):
        raise ValueError("keep the summary outside the campaign")
    receipt = read(run/"receipt.json")["sha256"]
    for path in ("start.json","ids.json","locked.json.gz","tables.bin","cases.gz"):
        if digest(run/path)!=receipt[path]:
            raise ValueError("archive changed")
    cfg = read(run/"start.json")["config"]
    n = cfg["locked"]["n"]
    groups = unpack(run/"locked.json.gz")[-n*len(PRIMARY):]
    if len(groups)!=n*4 or any(g["cell"]!=PRIMARY[i//n] for i,g in enumerate(groups)):
        raise ValueError("expected V10 two-job cohort")
    left,right = [],[]
    for g in groups:
        a,b,c = segments(g)
        left.append(dict(cell=g["cell"],words=(a,a)))
        right.append(dict(cell=g["cell"],words=(b,c)))
    # Use the older single-job scorer on each side of the RESET independently.
    before,after = Batch(left),Batch(right)
    junctions = before.lengths+1
    del groups,left,right
    tables = (run/"tables.bin").read_bytes()
    cases = []
    stride = n*len(CELLS)*4
    tail = n*4*4
    with gzip.open(run/"cases.gz","rb") as src:
        for i in range(0,len(tables),476):
            rows = decode(tables[i:i+476])
            first = before.score(rows)[1]
            last = after.score(rows)[1]
            # A wrong first-job tick is always earlier. Otherwise add the
            # actual offset of the second job, preserving the clean byte.
            offsets = np.where(last[:,:,1]<0,255,junctions+last[:,:,1])
            offsets = np.where(first[:,:,1]<0,offsets,first[:,:,1])
            combined = np.stack((last[:,:,0],offsets),axis=2).astype(np.uint8)
            record = src.read(stride)
            if len(record)!=stride or record[-tail:]!=combined.tobytes():
                raise ValueError(f"job recomposition mismatch at table {i//476}")
            x,y = [(z[:,:,1]==-1).all(1) for z in (first,last)]
            cases.append([x.sum(),y.sum(),(x&y).sum(),(~x&y).sum(),(x&~y).sum(),
                          (~x&~y).sum(),((offsets>=128)&(offsets<255)).sum()])
        if src.read(1):
            raise ValueError("trailing cases")
    counts = np.asarray(cases,np.int64)
    ids = read(run/"ids.json")
    stream = StringIO()
    writer = csv.writer(stream,lineterminator="\n")
    writer.writerow(["panel","budget","policy","pairs","first_clean","second_clean","both_clean",
                     "only_first_failed","only_second_failed","both_failed","members_first_error_after_127",
                     "first_rate","second_rate","both_rate","penalty"])
    for name,panel in cfg["panels"].items():
        for b in map(str,cfg["budgets"]):
            for arm in panel["arms"]:
                keys = [row[b][arm] for row in ids[name].values()]
                total = len(keys)*n*len(PRIMARY)
                v = counts[keys].sum(axis=0).tolist()
                if sum(v[2:6])!=total or v[1]-v[2]!=v[3]:
                    raise ValueError("job totals disagree")
                writer.writerow([name,b,arm,total,*v,*(x/total for x in v[:4])])
    write(out,stream.getvalue().encode("utf-8"))
    print("Recomposed",n*4*len(cases),"two-job records across",len(cases),"distinct programs")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v10"))
    parser.add_argument("--out",type=Path,default=Path("build/v10-jobs.csv"))
    args = parser.parse_args()
    jobs(args.run,args.out)
