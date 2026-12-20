"""Fewest permitted installation changes that break a fixed score requirement.

Read only sealed scores, device assignments and the separately checked placement
maps. No new observations, optimization library or inference code are needed.
"""
from argparse import ArgumentParser
from collections import Counter
from functools import lru_cache
from gzip import decompress
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from tools.sentinel_summary import PRIMARY, SUITES, ARMS, require
from tools.pooled_summary import BUYERS

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(None)
def max_losses(n):
    """Largest L with Pr[Binomial(n,1/20) <= L] <= 1/20, via integer masses."""
    require(n>=1,"invalid sample size")
    threshold = 20**(n-1)
    term = 19**n
    cumulative = term
    k = 0
    while cumulative<=threshold:
        term = term*(n-k)//(19*(k+1))
        cumulative += term
        k += 1
    return k-1


def first_failure(start,fail_at,drops):
    """Smallest number of devices needed to reduce start to fail_at or lower."""
    remaining = start-fail_at
    if remaining<=0:
        return 0
    used = 0
    for drop,n in sorted(drops.items(),reverse=True):
        if drop<=0:
            continue
        if drop*n>=remaining:
            return used+(remaining+drop-1)//drop
        remaining -= drop*n
        used += n
    return None


def limits(n):
    changed = (n+9)//10
    # Given 80% wins and coverage, Pr_{1/2}(W >= 0.8 d)
    # <= ((3/2)^5 / 2^4)^(d/5) < 0.05 whenever d >= changed.
    require(20**5*243**changed < 512**changed,"win bound may be active separately")
    return dict(coverage=changed-1,share=-1,loss_upper=-max_losses(n)-1)


def analyze(groups,totals,candidate,peer):
    """Each key contains the installed row and ALL four jointly reachable rows."""
    n = sum(groups.values())
    families = tuple(totals)
    levels = dict.fromkeys(families,0)
    levels.update(limits(n))
    levels["mean"] = 0
    drops = {k:Counter() for k in levels}
    start = Counter()
    @lru_cache(None)
    def contribution(a,b):
        vals = {f:t[a]-t[b] for f,t in totals.items()}
        d = sum(vals.values())
        w,l = int(d>0),int(d<0)
        return dict(vals,coverage=w+l,share=w-4*l,loss_upper=-l,mean=d)
    for (installed,possible),count in groups.items():
        require(installed in possible and count>0,"impossible installation")
        def value(row):
            return contribution(row[candidate],row[peer])
        actual = value(installed)
        alternatives = list(map(value,possible))
        for key in levels:
            start[key] += count*actual[key]
            drops[key][actual[key]-min(v[key] for v in alternatives)] += count
    changes = {k:first_failure(start[k],v,drops[k]) for k,v in levels.items()}
    mean = changes.pop("mean")
    minimum = min((v for v in changes.values() if v is not None),default=None)
    first = [k for k,v in changes.items() if v==minimum and minimum is not None]
    require(start["coverage"]+5*start["loss_upper"]==start["share"],"invalid counts")
    return dict(installed=dict(start),minimum_changes=changes,first_failure=minimum,
                first_criteria=first,nonpositive_mean=mean)


def read(path):
    return json.loads(path.read_bytes())


def inputs(root,paired):
    name = "pooled" if paired else "v11"
    study = root/"runs"/name
    proof = read(root/"docs/pooled/certificates.json")["paired" if paired else "main"]
    seal = (study/"receipt.json").read_bytes()
    require(sha256(seal).hexdigest()==proof["receipt"],"different run")
    pins = json.loads(seal)["sha256"]
    def blob(filename):
        data = (study/filename).read_bytes()
        require(sha256(data).hexdigest()==pins[filename],"changed "+filename)
        return data
    placement = (root/f"runs/{name}-placements.bin.gz").read_bytes()
    require(sha256(placement).hexdigest()==proof["placements"],"changed orientations")
    ids = blob("ids.bin")
    scores = json.loads(decompress(blob("scores.json.gz")))
    cfg = json.loads(blob("start.json"))["config"]
    n = proof["menus"]
    if paired:
        first,panels,arms,shape,stored = cfg["first"],PRIMARY,BUYERS,2,2
        require(n==cfg["seeds"],"device count")
        entries = json.loads(blob("results.json"))
        focus = "pooled"
    else:
        first,panels,arms,shape,stored = cfg["seeds"][0],list(cfg["panels"]),ARMS,4,6
        require(cfg["seeds"]==list(range(first,first+n)),"device IDs")
        scores = {c:[r[c] for r in scores] for cs in SUITES.values() for c in cs}
        entries = {s:json.loads(decompress(blob(s+"-contrast.json.gz"))) for s in SUITES}
        focus = "standard"
    order = ("guarded","targeted",focus,"local")
    raw = decompress(placement)
    width = len(arms)*shape*len(panels)
    require(len(ids)==n*width and len(raw)==n*stored*36 and max(raw)<24,"assignment size")
    installed = [Random(seed+310513).randrange(4) for seed in range(first,first+n)]
    def groups(panel):
        pos = [((panels.index(panel)*shape+k)*len(arms)+arms.index(a))
               for a in order for k in (0,1)]
        count = Counter()
        for i,k in enumerate(installed):
            at = 36*(stored*i+PRIMARY.index(panel))
            rows = tuple(raw[j+1:j+9] for j in range(at,at+36,9))
            actual = rows[k]
            require(all(ids[i*width+offset]==a for offset,a in zip(pos,actual,strict=True)),
                    "deployed policy disagrees with placement")
            scenario = tuple(sorted(rows))
            count[(actual,scenario)] += 1
        return count
    result = []
    for panel in PRIMARY:
        observed = groups(panel)
        for s,families in SUITES.items():
            m, = {x["groups"] for c in families for x in scores[c]}
            totals = {c:[x["complete"] for x in scores[c]] for c in families}
            buyer = "targeted" if s in ("long","short") else focus
            for b in (1,2):
                selected = entries[s]["panels"][panel][str(b)]
                if paired:
                    selected = selected["contrasts"]
                for peer in ("guarded","local"):
                    row = analyze(observed,totals,2*order.index(buyer)+b-1,2*order.index(peer)+b-1)
                    doc = selected[buyer+"-"+peer]
                    v = row["installed"]
                    require(v["coverage"]==doc["wins"]+doc["losses"] and
                            v["loss_upper"]==-doc["losses"] and v["mean"]/(4*n*m)==doc["gain"] and
                            all(v[c]/(n*m)==doc["by_cell"][c] for c in families),
                            "different installed totals")
                    result.append(dict(suite=s,panel=panel,budget=b,buyer=buyer,peer=peer,**row))
    return dict(seeds=n,receipt=proof["receipt"],placements=proof["placements"],
                loss_limit=max_losses(n),comparisons=result)


def audit(root=ROOT):
    return dict(format="counterpoint.placement.sensitivity.v1",
                checker=sha256(Path(__file__).read_bytes()).hexdigest(),
                main=inputs(root,False),paired=inputs(root,True))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="write a new result outside the sealed runs")
    args = parser.parse_args()
    report = audit()
    if args.out:
        require(not args.out.resolve().is_relative_to(ROOT/"runs"),"protect archives")
        with args.out.open("x",encoding="utf-8",newline="\n") as f:
            json.dump(report,f,indent=2)
            f.write("\n")
    else:
        require(report==read(ROOT/"docs/pooled/sensitivity.json"),"sensitivity differs")
    for study in ("main","paired"):
        data = report[study]
        print(study,len(data["comparisons"]),"rows checked, maximum losses",data["loss_limit"])
