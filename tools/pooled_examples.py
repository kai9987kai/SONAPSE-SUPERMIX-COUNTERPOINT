"""Offline examples for every attainable pair of controllers in the follow-up.

For each family and ordered controller pair, count all nine possible joint
outcomes and record the first case in each nonempty cell. A single inspected
trace also determines the member without checks. No fitting takes place here.
"""
from argparse import ArgumentParser
from base64 import b64encode
import json
from pathlib import Path

import numpy as np

from challenge.domain import ACTIONS,EVENTS
from challenge.learn import ACCESS,PROBES
from tools.audit_pooled import BUYERS,PAIRS,PANELS,RECORD,SIZE,check,digest,registration
from tools.pooled_statistics import outcomes
from tools.sentinel_inputs import groups


def encode(raw):
    return b64encode(raw).decode("ascii")


def partitions(original,inspected):
    """Status per program is 0 for fail, 1 for pass only before, 2 for both."""
    n,p = original.shape
    check(p==24 and n and original.shape==inspected.shape and
          np.all((inspected<=original)&((inspected==0)|(inspected==1))&
                 ((original==0)|(original==1))),"invalid pair indicators")
    state = (original.astype(np.uint8)+inspected.astype(np.uint8)).T.copy()
    counts,first = [],set()
    # Intersect profiles using all programs jointly before projecting onto two
    # of them. The representative of a union must be its earliest member.
    _,index,freq = np.unique(state.T,axis=0,return_index=True,return_counts=True)
    order = np.argsort(index)
    index = index[order]
    signatures = state[:,index]
    weight = freq[order]
    for left in signatures:
        for right in signatures:
            cell = 3*left+right
            totals = np.bincount(cell,weights=weight,minlength=9).astype(np.int64)
            check(totals.sum()==n,"profile multiplicities")
            entries = []
            for k in range(9):
                if totals[k]:
                    i = int(index[(cell==k).argmax()])
                    first.add(i)
                    entries.append([int(totals[k]),i])
                else:
                    entries.append([0,None])
            counts.append(entries)
    return counts,first


def examples(run,original,inspected,indices,n):
    result = {}
    a = groups(run/"inputs"/(original+".json.gz"))
    b = groups(run/"inputs"/(inspected+".json.gz"))
    total = 0
    for i,(old,new) in enumerate(zip(a,b,strict=True)):
        total += 1
        if i not in indices:
            continue
        check(old["index"]==new["index"]==i and old["cell"]==original and new["cell"]==inspected,
              "missing paired position")
        check(len(old["words"])==len(new["words"])==2,"expected two members")
        encoded = []
        for x,y in zip(old["words"],new["words"],strict=True):
            parts = bytes(y).split(b"\x0c")
            check(len(parts) in (3,4) and b"\x0c".join(parts[:-3]+parts[-1:])==bytes(x),
                  "unmatched paired words")
            encoded.append(encode(bytes(y)))
        result[str(i)] = encoded
    check(total==n and len(result)==len(indices),"missing representative")
    return result


def build(run):
    cfg,ids,dev = registration(run)
    n = cfg["pairs_per_family"]
    values = outcomes(run,n)
    cells = {}
    for inspected,original in PAIRS:
        counts,first = partitions(values[original],values[inspected])
        words = examples(run,original,inspected,first,n)
        cells[original] = dict(match=inspected,counts=counts,examples=words)
        print(original,inspected,len(words),"unique examples",flush=True)
    blocks = []
    for key in range(cfg["first"],cfg["first"]+len(ids),SIZE):
        blocks.append(encode((run/"answers"/f"{key}.bin.gz").read_bytes()))
    raw = (run/"tables.bin").read_bytes()
    check(len(raw)==24*476,"wrong controller count")
    return dict(format="counterpoint.paired.examples.v1",receipt=digest(run/"receipt.json"),
                mode="development" if dev else "locked",first=cfg["first"],seeds=len(ids),
                perFamily=n,panels=PANELS,buyers=BUYERS,size=SIZE,width=RECORD.size,
                events=EVENTS,actions=ACTIONS,access=ACCESS,probes=PROBES,
                programs=encode(raw),answers=blocks,families=cells)


def publish(run,path,verify=False):
    check(not path.resolve().is_relative_to(run.resolve()),"protect study archive")
    data = build(run)
    raw = ("globalThis.PairedExamples = "+json.dumps(data,separators=(",",":"))+";\n").encode()
    if verify or path.exists():
        check(path.read_bytes()==raw,"missing or changed export")
    else:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    print(path,len(raw),digest(path),flush=True)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    publish(args.run.resolve(),args.out,args.verify)
