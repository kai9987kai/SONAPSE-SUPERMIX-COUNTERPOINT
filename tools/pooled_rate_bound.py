"""Check intervals of impossible inspection rates for any protected four-answer tree.

This verifier uses only integers, fractions, archived counts and the reference
controller. It neither fits a deployment nor assumes a numerical solver was right.
"""
from argparse import ArgumentParser
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path

from tools.pooled_certificates import (ROOT, ORDER, WINDOWS, digest, enumerate_plans, groups_for,
                                       population, read)
from tools.pooled_mixture import points, regions, interpolate, summarize_cells
from tools.sentinel_summary import SUITES, require

REPORT = ROOT/"docs/pooled/rate-bound.json"
PLAN = ROOT/"docs/pooled-rate-bound-plan.md"
DEN = 1000
SCALE = 2**30
LENGTHS = (("single","short"),("double","long"))
MODES = {"guarded":("guarded",),"both":("guarded","local")}
BUDGETS = (1,2)


def source():
    run = ROOT/"runs/pooled"
    frozen = read(ROOT/"docs/pooled/bounds.json")
    receipt = run/"receipt.json"
    pins = read(receipt)["sha256"]
    require(frozen["receipt"]==digest(receipt) and tuple(frozen["leaders"])==ORDER and
            frozen["order"]==["guarded","targeted","pooled","local"],"wrong follow-up")
    for key in ("start.json","tables.bin","scores.json.gz"):
        require(digest(run/key)==pins[key],"altered input "+key)
    cfg = read(run/"start.json")["config"]
    layout = gzip.decompress((ROOT/"runs/pooled-placements.bin.gz").read_bytes())
    require(sha256(layout).hexdigest()==frozen["placements"] and
            len(layout)==cfg["seeds"]*72 and cfg["seeds"]==frozen["seeds"],"wrong menus")
    records = json.loads(gzip.decompress((run/"scores.json.gz").read_bytes()))
    for group in SUITES.values():
        for c in group:
            require(len(records[c])==24 and all(r["groups"]==cfg["pairs_per_family"] and
                    0<=r["complete"]<=r["groups"] for r in records[c]),"bad score")
    scores = {c:[r["complete"] for r in row] for c,row in records.items()}
    reference = (run/"tables.bin").read_bytes()[:476]
    return frozen,cfg,layout,scores,reference


def projection(counts,scores,peers):
    """Recompute the actual Targeted strategy over every possible installation."""
    tests = []
    lines = []
    n = 4*sum(counts.values())
    for peer in peers:
        for budget in BUDGETS:
            for bare,checked in LENGTHS:
                family = [[0,0] for _ in range(4)]
                devices = Counter()
                for rows,count in counts.items():
                    for row in rows:
                        buyer = row[budget+2]
                        base = row[budget+(6 if peer=="local" else 0)]
                        require(base or buyer==0,"lost an exact assignment")
                        difference = [0,0]
                        for j,suite in enumerate((bare,checked)):
                            for k,c in enumerate(SUITES[suite]):
                                d = scores[c][buyer]-scores[c][base]
                                difference[j] += d
                                family[k][j] += count*d
                        devices[tuple(difference)] += count
                require(sum(devices.values())==n,"placement count")
                tests.append((family,devices))
                lines.extend(family)
                lines.extend(devices)
    def admitted(q,strict):
        for family,devices in tests:
            if any(interpolate(line,q)<int(strict) for line in family):
                return False
            wins = sum(m for line,m in devices.items() if interpolate(line,q)>0)
            losses = sum(m for line,m in devices.items() if interpolate(line,q)<0)
            if 10*(wins+losses)<n or wins<4*losses or 20*losses>n:
                return False
        return True
    cuts = points(lines)
    return dict(placements=n,comparisons=len(tests),roots=len(cuts),
                nonnegative=regions(cuts,lambda q:admitted(q,False)),
                positive=regions(cuts,lambda q:admitted(q,True)))


def margins(pairs,lo,hi,size):
    """Relax each constraint separately over a closed interval. Four rows per tree."""
    def value(pair,q):
        return (DEN-q)*pair[0]+q*pair[1]
    require(len(pairs)==4 and all(len(row)==4 for row in pairs),"need four placements and four families")
    by_family = [tuple(map(sum,zip(*col,strict=True))) for col in zip(*pairs,strict=True)]
    bound = [20*max(value(v,lo),value(v,hi)) for v in by_family]
    changes = wins = loss = 0
    for row in pairs:
        delta = tuple(map(sum,zip(*row,strict=True)))
        a,b = value(delta,lo),value(delta,hi)
        changes += a!=0 or b!=0
        wins += max(a,b)>0
        loss += max(a,b)<0
    # All slacks here use units of 1/(80*size*DEN) per menu.
    return (*bound,(20*changes-8)*size*DEN,4*(wins-4*loss)*size*DEN,(4-20*loss)*size*DEN)


def upper(blocks,scores,size,peers,shared,lo,hi,weights):
    """Upper-bound the weighted slacks using the best possible tree in each menu."""
    require(type(lo) is int and type(hi) is int and 0<=lo<hi<=DEN,"bad interval")
    require(weights and all(type(v) is int and v>0 for v in weights.values()) and
            sum(weights.values())==SCALE,"invalid multipliers")
    grouped = {}
    for name,w in weights.items():
        scope,peer,bare,budget,index = name.split("/")
        require(peer in peers and scope in (("range","full") if shared else ("range",))
                and bare in dict(LENGTHS) and budget in ("1","2") and len(index)==1 and index in "0123456",
                "unknown constraint")
        group = (peer,bare,int(budget)-1,(lo,hi) if scope=="range" else (DEN,DEN))
        grouped.setdefault(group,[]).append((int(index),w))
    def objective(programs,controls):
        result = 0
        for (peer,bare,j,span),coefficients in grouped.items():
            cells = tuple(zip(SUITES[bare],SUITES[dict(LENGTHS)[bare]],strict=True))
            pairs = [tuple((scores[c][a[j]]-scores[c][b[j]],scores[d][a[j]]-scores[d][b[j]])
                           for c,d in cells) for a,b in zip(programs,controls[peer],strict=True)]
            limits = margins(pairs,*span,size)
            result += sum(limits[i]*w for i,w in coefficients)
        return result
    return sum(weight*max(objective(tree,controls) for tree in programs)
               for weight,controls,programs in blocks)


def check_cover(record,blocks,scores,m,peers,shared):
    """A list of closed intervals must cover every real rate from zero to the claim."""
    next_lo = 0
    for item in record["excluded"]:
        lo,hi = item["lo"],item["hi"]
        require(lo==next_lo,"gap between intervals")
        value = upper(blocks,scores,m,peers,shared,lo,hi,item["weights"])
        require(value<0 and str(value)==item["upper"],"unproved exclusion")
        next_lo = hi
    require(record["through"]==(next_lo if next_lo else None),"wrong exclusion range")
    expected = [next_lo,next_lo+1] if next_lo<DEN else None
    require(record["unresolved"]==expected,"incorrect next interval")
    return next_lo


def verify(doc):
    frozen,cfg,layout,scores,reference = source()
    require(doc["format"]=="counterpoint.rate-limit.v1" and doc["scale"]==SCALE and
            doc["denominator"]==DEN and doc["placements"]==frozen["placements"] and
            doc["receipt"]==frozen["receipt"] and doc["plan"]==digest(PLAN) and
            doc["verifier"]==digest(Path(__file__)) and doc["devices"]==cfg["seeds"],"wrong evidence")
    counts = population(layout,cfg["seeds"],cfg["first"],2)
    plans = enumerate_plans(reference)
    require(doc["panels"].keys()==WINDOWS.keys(),"missing panel")
    summary = []
    for panel,values in doc["panels"].items():
        groups = groups_for(panel,counts[panel],plans)
        require(values.keys()==MODES.keys(),"missing comparator")
        for key,r in values.items():
            peers = MODES[key]
            projected = projection(counts[panel],scores,peers)
            require(projected==r["targeted"],"wrong projected Targeted result")
            valid = projected["nonnegative"]
            for mode in ("known","shared"):
                end = check_cover(r[mode],groups,scores,cfg["pairs_per_family"],peers,mode=="shared")
                if end and (mode=="known" or (valid and valid[-1][2:]==[[1,1],True])):
                    require(all(lo[0]*DEN>end*lo[1] or (not closed and lo[0]*DEN==end*lo[1])
                                for lo,closed,_,_ in valid),"bound excludes an attainable result")
            summary.append((panel,key,r["known"]["through"],r["shared"]["through"],
                            summarize_cells(projected["positive"])))
    return summary


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=REPORT)
    args = parser.parse_args()
    print("Schedule and controls, exclusions for known and shared rates (per thousand), Targeted range")
    for row in verify(read(args.input)):
        print(*row)
