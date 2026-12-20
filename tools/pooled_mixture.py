"""Exact intervals of workload mixtures and a common empirical spread band.

All scores are evaluated after deployment. The optional --rate query takes
a percentage from 0 to 100. The registered tests stay at the endpoints.
"""
from argparse import ArgumentParser
from array import array
from collections import Counter
from fractions import Fraction
from gzip import decompress
from hashlib import sha256
from math import isqrt
from pathlib import Path
import json
import sys

from tools.pooled_sensitivity import limits
from tools.pooled_summary import BUYERS, PEERS, SUITES, PRIMARY, require

ROOT = Path(__file__).resolve().parents[1]
ORDER = ("long","short","double","single")
OPTIONS = ("targeted","pooled","standard","mean","balanced")
UNIT = 1_000_000


def digest(data):
    return sha256(data).hexdigest()


def interpolate(line,q):
    """Count scaled by the positive denominator of a rate."""
    return line[0]*(q.denominator-q.numerator)+line[1]*q.numerator


def points(lines):
    output = {Fraction(0),Fraction(1)}
    for off,on in lines:
        if off!=on and off*on<0:
            output.add(Fraction(off,off-on))
    return sorted(output)


def regions(roots,accept):
    """Represent open ends, closed ends and isolated rational points exactly."""
    def encode(q):
        return [q.numerator,q.denominator]
    cells = []
    start = None
    for j,edge in enumerate(roots):
        hit = accept(edge)
        if start is not None and not hit:
            cells.append([*start,encode(edge),False])
            start = None
        if start is None and hit:
            start = [encode(edge),True]
        right = j+1<len(roots) and accept((edge+roots[j+1])/2)
        if start is None and right:
            start = [encode(edge),False]
        if start is not None and not right:
            cells.append([*start,encode(edge),hit])
            start = None
    return cells


def inside(cells,q):
    for lo,left,hi,right in cells:
        a,b = Fraction(*lo),Fraction(*hi)
        if (q>a or (left and q==a)) and (q<b or (right and q==b)):
            return True
    return False


def summarize_cells(cells):
    def pct(x):
        return f"{100*float(Fraction(*x)):.4f}%"
    return " or ".join(("[" if a else "(")+pct(lo)+", "+pct(hi)+("]" if b else ")")
                       for lo,a,hi,b in cells) or "none"


def add_axis(peaks,draws,center):
    """Update maxima in millionths with a conservative integer rounding."""
    deviations = [abs(v-center) for v in draws]
    require(len(peaks)==len(deviations)>0,"missing samples")
    scale = 1+isqrt(max(0,sum(x*x for x in deviations)-1)//len(peaks))
    for i,x in enumerate(deviations):
        ratio = (x*UNIT+scale-1)//scale
        if ratio>peaks[i]:
            peaks[i] = ratio
    return scale


def crossed_endpoint(ordered,denom,q):
    """Repeat the registered binary64 interpolation, including fractional index rounding."""
    index = (len(ordered)-1)*q
    j = int(index)
    weight = index-j
    a = ordered[j]/denom
    b = ordered[min(j+1,len(ordered)-1)]/denom
    return a+(b-a)*weight if weight<0.5 else b-(b-a)*(1-weight)


def family_counts(raw,ids,offset,buyer,peer,cells):
    n = len(ids)//28
    pairs = Counter(zip(ids[offset+buyer::28],ids[offset+peer::28],strict=True))
    require(sum(pairs.values())==n and len(cells)==2,"profile count")
    by = [[0,0] for _ in range(4)]
    counts = Counter()
    for (x,y),freq in pairs.items():
        times = [0,0]
        for t,suite in enumerate(cells):
            for j,k in enumerate(SUITES[suite]):
                delta = raw[k][x]["complete"]-raw[k][y]["complete"]
                by[j][t] += freq*delta
                times[t] += delta
        counts[tuple(times)] += freq
    return by,counts


def evaluate(item,q,n,max_loss):
    wins = losses = 0
    for line,count in item["scores"].items():
        v = interpolate(line,q)
        wins += count*(v>0)
        losses += count*(v<0)
    changes = wins+losses
    family = [interpolate(line,q) for line in item["family"]]
    lower = interpolate(item["lower"],q)
    # The exact win lower bound follows from share and coverage for these n.
    ok = (min(family)>0 and changes*10>=n and wins>=4*losses and losses<=max_loss)
    return dict(five=ok,band=ok and lower>0,wins=wins,losses=losses,mean=sum(family),
                worst=min(family),lower=lower)


def experiment(run,source):
    seal = (run/"receipt.json").read_bytes()
    entries = json.loads(seal)["sha256"]
    def read(name):
        blob = (run/name).read_bytes()
        require(digest(blob)==entries[name],"changed "+name)
        return blob
    config = json.loads(read("start.json"))["config"]
    n,m,d = [config[k] for k in ("seeds","pairs_per_family","draws")]
    max_loss = -1-limits(n)["loss_upper"]
    records = json.loads(read("results.json"))
    ids = read("ids.bin")
    training = json.loads(read("training.json"))
    require(tuple(training["panels"])==PRIMARY and tuple(training["arms"])==BUYERS
            and len(ids)==28*n and max(ids)<24,"assignment order")
    raw = json.loads(decompress(read("scores.json.gz")))
    scores = array("q")
    draws = decompress(source.read_bytes())
    scores.frombytes(draws)
    if sys.byteorder!="little":
        scores.byteswap()
    require(len(scores)==112*d and min(scores)>=0 and max(scores)<=4*m*n,"bad joint sample file")
    peaks = [0]*d
    results = []
    for buyer in OPTIONS:
        for peer in PEERS:
            ai,zi = BUYERS.index(buyer),BUYERS.index(peer)
            for length,other in (("double","long"),("single","short")):
                for j,p in enumerate(PRIMARY):
                    for b in (1,2):
                        location = 7*(2*j+b-1)
                        cells = (length,other)
                        family,device = family_counts(raw,ids,location,ai,zi,cells)
                        centers = list(map(sum,zip(*family,strict=True)))
                        scales = []
                        for t,suite in enumerate(cells):
                            offset = 28*ORDER.index(suite)+location
                            sample = [u-v for u,v in zip(scores[offset+ai::112],scores[offset+zi::112],strict=True)]
                            scales.append(add_axis(peaks,sample,centers[t]))
                            val = records[suite]["panels"][p][str(b)]["contrasts"][buyer+"-"+peer]
                            ordered = sorted(sample)
                            for i,q in enumerate((.025,.975)):
                                x = crossed_endpoint(ordered,4*n*m,q)
                                require(x==val["crossed95"][i],"different crossed interval")
                            require(centers[t]/(4*n*m)==val["gain"] and
                                    sum(w for row,w in device.items() if row[t]>0)==val["wins"] and
                                    sum(w for row,w in device.items() if row[t]<0)==val["losses"] and
                                    all(family[k][t]/(n*m)==val["by_cell"][f]
                                        for k,f in enumerate(SUITES[suite])),"different endpoint")
                        results.append(dict(buyer=buyer,peer=peer,length=length,panel=p,budget=b,
                                            family=family,centers=centers,scales=scales,scores=device))
    critical = sorted(peaks)[d-d//20-1]
    for r in results:
        r["lower"] = [v-(u*critical+UNIT-1)//UNIT for v,u in zip(r["centers"],r["scales"],strict=True)]
    proof = dict(format="counterpoint.mixture.v1",receipt=digest(seal),seeds=n,pairs=4*m,draws=d,
                 samples=digest(draws),critical=critical,unit=UNIT,loss_limit=max_loss,
                 covered=sum(v<=critical for v in peaks),checker=digest(Path(__file__).read_bytes()),
                 generator=digest((ROOT/"tools/pooled_draws.py").read_bytes()),
                 plan=digest((ROOT/"docs/pooled-mixture-plan.md").read_bytes()))
    return results,proof


def report(run,source):
    rows,doc = experiment(run,source)
    n,k = doc["seeds"],doc["loss_limit"]
    tests = ("five","band")
    grid = [Fraction(i,100) for i in range(101)]
    for r in rows:
        roots = points([*r["family"],*r["scores"],r["lower"]])
        for label in tests:
            def accepted(q):
                return evaluate(r,q,n,k)[label]
            r[label] = regions(roots,accepted)
            require(all(inside(r[label],q)==accepted(q) for q in grid),"missed change of sign")
        del r["scores"]
    doc["conditions"] = rows
    groups = []
    for a in OPTIONS:
        for z in (*PEERS,"both"):
            active = [r for r in rows if r["buyer"]==a and (r["peer"]==z or z=="both")]
            record = dict(buyer=a,peer=z,conditions=len(active))
            require(len(active)==(16 if z=="both" else 8),"missing mixture comparison")
            for label in tests:
                ranges = [r[label] for r in active]
                def count(q):
                    return sum(inside(c,q) for c in ranges)
                cuts = {Fraction(0),Fraction(1)}
                for cells in ranges:
                    for lo,_,hi,_ in cells:
                        cuts.update((Fraction(*lo),Fraction(*hi)))
                record[label] = regions(sorted(cuts),lambda q:count(q)==len(active))
                record[label+"_grid"] = [count(q) for q in grid]
            groups.append(record)
    doc["groups"] = groups
    return doc


def browser(data):
    selected = {k:data[k] for k in ("format","receipt","seeds","draws","covered","groups","loss_limit")}
    selected["conditions"] = [{k:r[k] for k in ("buyer","peer","length","panel","budget","lower")}
                              for r in data["conditions"]]
    return ("globalThis.PairedRates = "+json.dumps(selected,separators=(",",":"))+";\n").encode("ascii")


def status(doc,rate,buyer,peer):
    require(0<=rate<=1,"use a percentage from zero to 100")
    for r in doc["groups"]:
        if r["buyer"]==buyer and r["peer"]==peer:
            yield f"{buyer.title()} vs {peer.title()} on {r['conditions']} conditions"
            for key,text in (("five","Family and device thresholds"),("band","Also above the common spread band")):
                yield text+"    "+summarize_cells(r[key])
    yield f"{float(100*rate):.4f}% of jobs inspected. Positive lower band and five thresholds required below."
    for r in doc["conditions"]:
        if r["buyer"]!=buyer or (peer!="both" and r["peer"]!=peer):
            continue
        gain = 100*interpolate(r["centers"],rate)/(rate.denominator*doc["seeds"]*doc["pairs"])
        keep = inside(r["band"],rate)
        yield (f"{r['peer']:7} {r['length']:6} {r['panel']:8} {r['budget']}    {gain:+.4f} pp   "
               +("met" if keep else "missed"))
    yield "Descriptive sensitivity only. The two registered endpoints are unchanged."


def store_or_verify(doc,target,script):
    for path,blob in ((target,(json.dumps(doc,indent=2)+"\n").encode("utf-8")),(script,browser(doc))):
        if path.exists():
            require(path.read_bytes()==blob,"mismatch in "+str(path))
        else:
            require(not path.resolve().is_relative_to(ROOT/"runs"),"protect sealed studies")
            with path.open("xb") as stream:
                stream.write(blob)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=ROOT/"runs/pooled")
    parser.add_argument("--draws",type=Path,default=ROOT/"runs/pooled-mixture.bin.gz")
    parser.add_argument("--out",type=Path,default=ROOT/"docs/pooled/mixtures.json")
    parser.add_argument("--web",type=Path,default=ROOT/"demo/paired-rates.js")
    parser.add_argument("--record",action="store_true",help="create or compare outputs")
    parser.add_argument("--verify",action="store_true",help="recalculate from the joint score file")
    parser.add_argument("--rate",default=100,type=Fraction,help="percentage of jobs with both checks")
    parser.add_argument("--buyer",choices=OPTIONS,default="targeted")
    parser.add_argument("--peer",choices=(*PEERS,"both"),default="guarded")
    args = parser.parse_args()
    if not 0<=args.rate<=100:
        parser.error("--rate expects a percentage from zero through 100")
    if args.record or args.verify:
        result = report(args.run,args.draws)
        if args.record:
            store_or_verify(result,args.out,args.web)
        else:
            require(result==json.loads(args.out.read_bytes()),"different mixture analysis")
            require(browser(result)==args.web.read_bytes(),"different mixture viewer")
    else:
        result = json.loads(args.out.read_bytes())
        require(result["receipt"]==digest((args.run/"receipt.json").read_bytes()),"wrong study")
    print("\n".join(status(result,Fraction(args.rate)/100,args.buyer,args.peer)))
