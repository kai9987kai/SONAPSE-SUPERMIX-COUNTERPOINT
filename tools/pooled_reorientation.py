"""Independently switch actual deployment rows and verify every tipping point."""
from argparse import ArgumentParser
from hashlib import sha256
from gzip import decompress
import json
from pathlib import Path

import numpy as np
from scipy.stats import binom

ROOT = Path(__file__).resolve().parents[1]


def check(value,message):
    if not value:
        raise ValueError(message)


def loss_cut(n):
    # The largest observed loss count whose one-sided upper bound is at most 5%.
    k = int(binom.ppf(.05,n,.05))
    if binom.cdf(k,n,.05)>.05:
        k -= 1
    check(binom.cdf(k,n,.05)<=.05<binom.cdf(k+1,n,.05),"loss limit")
    return k


def verify_count(values,actual,limit,k):
    """Check the last safe and first failing outcomes using distinct devices."""
    installed = values[np.arange(len(values)),actual]
    worst = values.argmin(axis=1)
    alternatives = values[np.arange(len(values)),worst]
    count = int(installed.sum())
    if k==0:
        check(count<=limit,"failure already claimed")
        return None
    check(count>limit,"unexpected failure")
    if k is None:
        check(alternatives.sum()>limit,"possible failure missing")
        return None
    check(0<k<=len(values),"invalid number of changes")
    order = np.argsort(alternatives-installed,kind="stable")
    switches = order[:k]
    last = switches[-1]
    changed = actual.copy()
    changed[switches] = worst[switches]
    check(np.count_nonzero(actual!=changed)==k,"ineffective switch")
    after = int(values[np.arange(len(values)),changed].sum())
    before = after+int(installed[last])-int(alternatives[last])
    check(before>limit>=after,"wrong tipping point")
    return [before,after]


def compute(root,name,record):
    follow = name=="pooled"
    run = root/"runs"/name
    digest = lambda b:sha256(b).hexdigest()
    cert = (run/"receipt.json").read_bytes()
    check(digest(cert)==record["receipt"],"unexpected receipt")
    def read(fname):
        data = (run/fname).read_bytes()
        check(digest(data)==json.loads(cert)["sha256"][fname],"wrong source")
        return data
    n = record["seeds"]
    if follow:
        training = json.loads(read("training.json"))
        arms,panels = training["arms"],training["panels"]
        shape = training["shape"]
        agenda = ["guarded","targeted","pooled","local"]
    else:
        cfg = json.loads(read("start.json"))["config"]
        panels = list(cfg["panels"])
        arms = cfg["panels"]["pulse"]["arms"]
        shape = [n,len(panels),len(cfg["budgets"]),len(arms)]
        agenda = ["guarded","targeted","standard","local"]
    ids = np.frombuffer(read("ids.bin"),dtype="u1").reshape(shape)
    raw = (root/f"runs/{name}-placements.bin.gz").read_bytes()
    check(digest(raw)==record["placements"],"different placement file")
    groups = np.frombuffer(decompress(raw),dtype="u1").reshape(n,-1,4,9)[:,:2]
    check(np.array_equal(groups[:,0,:,0],groups[:,1,:,0]),"different drawings")
    data = groups[:,:,:,1:].reshape(n,2,4,4,2)
    original = ids[:,[panels.index(p) for p in ("pulse","blackout")],:2]
    original = original[:,:,:,[arms.index(a) for a in agenda]].swapaxes(2,3)
    # Find a common placement by matching programs. Never use a seed generator.
    match = (original[:,:,None,:,:]==data).all(axis=(1,3,4))
    check(match.any(axis=1).all(),"deployments cannot share one orientation")
    actual = match.argmax(axis=1)
    scores = json.loads(decompress(read("scores.json.gz")))
    cut = loss_cut(n)
    check(cut==record["loss_limit"],"different loss cutoff")
    conditions = []
    for row in record["comparisons"]:
        key = [row[x] for x in ("suite","panel","budget","buyer","peer")]
        suite,panel,budget,buyer,peer = key
        variants = data[:,int(panel=="blackout"),:,:,budget-1]
        lhs,rhs = (variants[:,:,agenda.index(a)] for a in (buyer,peer))
        if follow:
            names = json.loads(read("results.json"))[suite]["cells"]
        else:
            names = json.loads(decompress(read(suite+"-contrast.json.gz")))["families"]
        values = {}
        for c in names:
            programs = scores[c] if follow else [item[c] for item in scores]
            lookup = np.array([p["complete"] for p in programs],dtype=np.int64)
            values[c] = lookup[lhs]-lookup[rhs]
        gap = sum(values.values())
        sign = np.sign(gap)
        values.update(mean=gap,coverage=abs(sign),share=np.where(sign==1,1,4*sign),
                      loss_upper=np.minimum(sign,0))
        limits = dict.fromkeys(values,0)
        limits.update(coverage=(n-1)//10,share=-1,loss_upper=-cut-1)
        radius = row["minimum_changes"]
        check(set(radius)==set(values)-{"mean"},"wrong tests")
        first = min((v for v in radius.values() if v is not None),default=None)
        criteria = [k for k,v in radius.items() if v==first and first is not None]
        check(row["first_failure"]==first and row["first_criteria"]==criteria,"wrong first failure")
        boundary = {}
        for k,v in values.items():
            check(int(v[np.arange(n),actual].sum())==row["installed"][k],"wrong installed scores")
            boundary[k] = verify_count(v,actual,limits[k],row["nonpositive_mean"] if k=="mean" else radius[k])
        conditions.append(dict(key=key,boundary=boundary))
    check(len({tuple(c["key"]) for c in conditions})==32,"missing conditions")
    return conditions


def audit(root=ROOT):
    raw = (root/"docs/pooled/sensitivity.json").read_bytes()
    source = json.loads(raw)
    return dict(format="counterpoint.placement.verification.v1",
                checker=sha256(Path(__file__).read_bytes()).hexdigest(),source=sha256(raw).hexdigest(),
                main=compute(root,"v11",source["main"]),paired=compute(root,"pooled",source["paired"]))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    report = audit()
    if args.out:
        check(not args.out.resolve().is_relative_to(ROOT/"runs"),"protected archive")
        with args.out.open("x",encoding="utf-8",newline="\n") as f:
            json.dump(report,f,indent=2)
            f.write("\n")
    else:
        check(report==json.loads((ROOT/"docs/pooled/reorientation.json").read_bytes()),"boundary changed")
    print("Checked",sum(len(x["boundary"]) for name in ("main","paired") for x in report[name]),
          "conditions at their installation limits")
