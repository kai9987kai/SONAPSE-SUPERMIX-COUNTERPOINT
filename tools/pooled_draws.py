"""Recover the original joint score draws, retaining the pairing across all views."""
from argparse import ArgumentParser
from gzip import compress,decompress
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np

from tools.audit_pooled import ROOT, BUYERS, PANELS, ORDER, registration, check, read
from tools.pooled_statistics import draws, outcomes


def collect(run):
    cfg,ids,_ = registration(run)
    data = outcomes(run,cfg["pairs_per_family"])
    rows,_,_ = draws(cfg,ids,data)
    actual = read(run/"results.json")
    denom = 4*cfg["seeds"]*cfg["pairs_per_family"]
    check(rows.shape==(cfg["draws"],4,2,2,7) and 0<=rows.min()<=rows.max()<=denom,"draw size")
    check(np.all(rows[:,:2]<=rows[:,2:]),"broken joint outcomes")
    count = 0
    for i,name in enumerate(ORDER):
        for j,p in enumerate(PANELS):
            for b in (1,2):
                selected = rows[:,i,j,b-1,:]
                for key,doc in actual[name]["panels"][p][str(b)]["contrasts"].items():
                    x,y = (BUYERS.index(a) for a in key.split("-"))
                    diff = selected[:,x]-selected[:,y]
                    ci = np.quantile(diff,[.025,.975])/denom
                    check(np.allclose(ci,doc["crossed95"],atol=1e-14,rtol=0),"crossed interval changed")
                    count += 1
    check(count==256,"missing registered contrasts")
    return rows.astype("<i8",copy=False).tobytes()


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=ROOT/"runs/pooled")
    parser.add_argument("--out",type=Path,default=ROOT/"runs/pooled-mixture.bin.gz")
    args = parser.parse_args()
    check(not args.out.resolve().is_relative_to(args.run.resolve()),"sealed archive")
    start = perf_counter()
    data = collect(args.run)
    if args.out.exists():
        check(decompress(args.out.read_bytes())==data,"different recorded score draws")
    else:
        packed = compress(data,5,mtime=0)
        with args.out.open("xb") as stream:
            stream.write(packed)
    print("256 joint intervals, raw bytes",len(data),sha256(data).hexdigest(),
          "in",round(perf_counter()-start,2),"s")
