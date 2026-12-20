"""Verify the joint upper bounds for both studies using only the standard library.

The calculation reads the public four-position archives and the first CPT1
table. It rebuilds the response partitions and every nested checkpoint map
without calling the survey, inverse planner, LP, or either statistics engine.
Checks the upper witnesses only. An open case is never a proof of success.
"""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
import gzip
from hashlib import sha256
from itertools import combinations, permutations, product
from math import exp
import json
from pathlib import Path
from random import Random

from tools.sentinel_summary import SUITES,require

ROOT = Path(__file__).resolve().parents[1]
PORTS = (4,5,6,8)
ORDERS = tuple(permutations(PORTS))
# In the V5 elementary-map order, map IDs 0,7,8,11 mean idle, cancel,
# arm and swap. Leading programs occur in their original product order.
ORDER = tuple(ORDERS.index(row) for row in permutations((8,5,4,6)))
WINDOWS = {"pulse":("any","flag","any","flag"),"blackout":("any","any","read","read")}
LENGTHS = {"inspected":("long","short"),"original":("double","single")}
RULES = ("coverage","share","loss")
SCALE = 1<<22


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


@lru_cache(None)
def label(true,chosen):
    """Undo the physical wiring in a deployed map to get its scoring ID."""
    t,d = ORDERS[true],ORDERS[chosen]
    return ORDERS.index(tuple(d[t.index(c)] for c in PORTS))


def partitions(reference):
    """Apply just the device command through each of the 24 possible wirings."""
    require(len(reference)==476 and reference[:8]==b"CPT1\x12\x0d\0\0","expected 18-state CPT1")
    clean = [(),(0,),(1,),(2,),(3,),*product((0,1),(2,3))]
    access = clean+[p+(4,) for p in clean]
    probes = ((9,),(10,),(0,7,9))
    def answer(word):
        s = 0
        for event in word:
            pos = 8+2*(13*s+event)
            s,y = reference[pos:pos+2]
        return y
    # Always include the uninformative partition, including after a repeat.
    menus = {name:{(0,)*24} for name in ("any","read","flag")}
    for i,prefix in enumerate(access):
        for j,suffix in enumerate(probes):
            for socket in range(4):
                outputs = tuple(answer(prefix+(wire[socket],)+suffix) for wire in ORDERS)
                menus["any"].add(outputs)
                if i>=9 and j==2:
                    menus["flag"].add(outputs)
                if j<2:
                    menus["read"].add(outputs)
    return menus


def enumerate_plans(reference):
    """Each branch uses one shared question. Each orientation records two 5-bit IDs."""
    menus = partitions(reference)

    @lru_cache(None)
    def split(kind,live):
        found = set()
        for votes in menus[kind]:
            groups = {}
            for key in live:
                groups.setdefault(votes[key],[]).append(key)
            found.add(tuple(tuple(group) for group in groups.values()))
        return found

    @lru_cache(None)
    def visit(live,active,slots):
        choices = set()
        checkpoint = {3:0,1:1}.get(len(slots))
        for children in split(slots[0],live):
            branch = []
            for group in children:
                supported = tuple(r for r in active if r[1] in group)
                if not supported:
                    continue
                prefix = 0
                if checkpoint is not None and supported[0][2+checkpoint] is not None:
                    if any(row[2+checkpoint] and row[1]!=group[0] for row in supported):
                        break
                    for i,t,*_ in supported:
                        prefix |= label(t,group[0]) << (10*i+5*checkpoint)
                if len(slots)==1:
                    branch.append((prefix,))
                else:
                    rest = visit(group,supported,slots[1:])
                    if not rest:
                        break
                    branch.append(tuple(prefix|later for later in rest))
            else:
                choices.update(sum(xs) for xs in product(*branch))
        return frozenset(choices)

    def plans(group,panel,final_only=False):
        active = tuple((i,t,None,False) if final_only else (i,t,u==0,v==0)
                       for i,(t,u,v,_,_) in enumerate(group))
        return {tuple(((word>>(i*10))&31,(word>>(i*10+5))&31) for i in range(4))
                for word in visit(ORDER,active,WINDOWS[panel])}
    return plans


@lru_cache(None)
def orientations(order):
    return tuple(ORDERS.index(tuple(PORTS[order.index(port)^flip] for port in PORTS))
                 for flip in range(4))


def population(raw,n,first,stride):
    """Reconstruct the public Tile drawing and count aligned controller maps."""
    require(len(raw)==36*n*stride,"placement archive size")
    panels = {p:Counter() for p in WINDOWS}
    for i in range(n):
        expected = orientations(tuple(Random(first+i+227411).sample(PORTS,4)))
        for j,p in enumerate(panels):
            a = 36*(i*stride+j)
            block = raw[a:a+36]
            require(tuple(block[::9])==expected,"wrong public drawing")
            panels[p][tuple(sorted(block[k:k+9] for k in range(0,36,9)))] += 1
    return panels


def groups_for(panel,raw,plans):
    groups = Counter()
    checked = {}
    for rows,n in raw.items():
        key = tuple((r[0],r[1],r[2],r[7],r[8]) for r in rows)
        if key not in checked:
            checked[key] = plans(key,panel)
            require(tuple(r[1:3] for r in key) in checked[key],"unreachable Guarded map")
        for j in (3,5):
            require(tuple(tuple(r[j:j+2]) for r in rows) in checked[key],"unreachable new buyer")
        require(all(r[7+k] or not r[1+k] for r in rows for k in (0,1)),"broken Local protection")
        groups[key] += n
    return [(n,{"guarded":tuple(r[1:3] for r in key),"local":tuple(r[3:5] for r in key)},
             checked[key]) for key,n in groups.items()]


def evidence(suites,cells,include_mean=False):
    scores = {s:[[cells[c][i]["complete"] for c in SUITES[s]] for i in range(24)]
              for s in suites}
    m, = {r["groups"] for s in suites for c in SUITES[s] for r in cells[c]}
    @lru_cache(None)
    def diff(s,a,b):
        return tuple(x-y for x,y in zip(scores[s][a],scores[s][b],strict=True))

    def slacks(candidate,base):
        result = {}
        for peer,program in base.items():
            for s in suites:
                for b in (0,1):
                    prefix = f"{peer}/{s}/{b+1}/"
                    delta = [diff(s,x[b],y[b]) for x,y in zip(candidate,program,strict=True)]
                    family = list(map(sum,zip(*delta,strict=True)))
                    for c,f in zip(SUITES[s],family,strict=True):
                        result[prefix+c] = f*20
                    changes = list(map(sum,delta))
                    wins,losses = sum(x>0 for x in changes),sum(x<0 for x in changes)
                    result[prefix+"coverage"] = (20*(wins+losses)-8)*m
                    result[prefix+"share"] = 4*(wins-4*losses)*m
                    result[prefix+"loss"] = (4-20*losses)*m
                    if include_mean and s in LENGTHS["original"] and peer=="guarded":
                        result[prefix+"mean"] = 5*sum(family)
        return result
    return slacks,m


def verify_multiplier(record,blocks,allowed,m):
    """An integer upper bound for any conditional distribution of legal plans."""
    size = sum(weight for weight,_ in blocks)
    weights = record["nonzero_weights"]
    require(set(weights)<=allowed and all(type(w) is int and w>0 for w in weights.values())
            and sum(weights.values())==SCALE,"unknown condition or invalid multiplier")
    upper = 0
    for count,rows in blocks:
        best = max(sum(row[k]*value for k,value in weights.items()) for row in rows)
        upper += count*best
    require(record["upper"]==upper and record["lower"]<=upper and
            record["denominator"]==80*size*m*SCALE,"upper bound failed")
    strict = any(k.split("/")[-1] not in RULES for k in weights)
    excluded = upper<0 or (upper==0 and strict)
    require(record["status"] in ("excluded","boundary","open") and
            (record["status"]=="excluded")==excluded,"wrong exclusion")
    if "worst_original_gain_upper" in record:
        mass = sum(v for k,v in weights.items() if k.endswith("/mean"))
        require(upper<0 and mass and record["worst_original_gain_upper"]==[upper,80*size*m*mass],
                "wrong original gain limit")
    return excluded


def certify(panel,counts,plans,cells,record,paired):
    groups = groups_for(panel,counts,plans)
    require(len(groups)==record["contexts"],"miscounted contexts")
    verified = rejected = 0
    limits = {}
    for name,suites in LENGTHS.items():
        suite = (record["simultaneous"] if paired else record)[name]
        values,m = evidence(suites,cells)
        blocks = [(n,[values(x,base) for x in options]) for n,base,options in groups]
        labels = [(s,b) for s in suites for b in (1,2)]
        for target in ("guarded","with_local"):
            results = suite[target]
            limit = 0
            require(len(results["tests"])==15,"missing subset")
            for size in range(1,5):
                for selected in combinations(labels,size):
                    key = ",".join(f"{s}{b}" for s,b in selected)
                    allowed = {f"{peer}/{s}/{b}/{v}" for peer in ("guarded","local")
                               for s,b in labels if ((s,b) in selected if peer=="guarded" else target=="with_local")
                               for v in (*SUITES[s],*RULES)}
                    excluded = verify_multiplier(results["tests"][key],blocks,allowed,m)
                    verified += 1
                    rejected += excluded
                    if not excluded:
                        limit = max(limit,size)
            require(limit==results["limit"],"wrong limit")
            limits[name+"_"+target] = limit
    if paired:
        values,m = evidence(tuple(SUITES),cells,True)
        blocks = [(n,[values(x,base) for x in options]) for n,base,options in groups]
        modes = ("checked_guarded","checked_both","checked_both_original_local")
        require(set(record["shared_workload_plan"])==set(modes),"missing shared comparisons")
        for mode in modes:
            allowed = {f"{peer}/{s}/{b}/{v}" for peer in ("guarded","local")
                       for s in SUITES if (s in LENGTHS["inspected"] and
                         (peer=="guarded" or mode!="checked_guarded")) or
                         (peer=="local" and mode=="checked_both_original_local")
                       for b in (1,2) for v in (*SUITES[s],*RULES)}
            for key in ("without_original_guarded","with_original_means"):
                if key=="with_original_means":
                    allowed.update(f"guarded/{s}/{b}/mean" for s in LENGTHS["original"] for b in (1,2))
                item = record["shared_workload_plan"][mode][key]
                rejected += verify_multiplier(item,blocks,allowed,m)
                verified += 1
    return dict(contexts=len(groups),maps=sum(len(x) for _,_,x in groups),
                verified=verified,excluded=rejected,limits=limits)


def integer_tail(patterns,n,x):
    """Compare a product of moment bounds with powers of ten using integers."""
    # At least 10% change and 80% wins imply W-L >= ceil(.6*ceil(n/10)).
    require(x>=1 and sum(patterns.values())==n,"invalid independent placement experiment")
    threshold = (3*((n+9)//10)+4)//5
    a,b = x.numerator,x.denominator
    top = b**threshold
    bottom = (4*a*b)**n*a**threshold
    for outcomes,count in patterns.items():
        best = max(w*a*a+l*b*b+(4-w-l)*a*b for w,l in outcomes)
        top *= best**count
    # Find k>=0 so the exact upper bound is <= 10^-k. No logarithms or
    # floating point estimates are trusted in the comparison.
    if top>=bottom:
        return 0
    k = max(0,(bottom.bit_length()-top.bit_length())*30103//100000)
    while top*10**k>bottom:
        k -= 1
    while top*10**(k+1)<=bottom:
        k += 1
    return k


def rational_limits(patterns,n):
    """Dual bounds on D at W >= 4L and on W/D with D >= 0.1 of placements."""
    points = {Fraction(0),Fraction(1)}
    multipliers = {Fraction(0)}
    for choices in patterns:
        require((0,0) in choices,"Guarded is always an available plan")
        for (a,b),(w,l) in combinations(choices,2):
            delta = (a+b)-(w+l)
            slope = (w-4*l)-(a-4*b)
            if delta:
                points.add(Fraction(a-w,delta))
            if slope and delta*slope>0:
                multipliers.add(Fraction(delta,slope))
    # W <= pD + M(p) for M(p)=sum of per-menu maxima of W - pD.
    # M is nonnegative because every menu allows Guarded itself.
    def share(p):
        mass = sum(k*max(w-p*(w+l) for w,l in opts) for opts,k in patterns.items())
        return p+10*mass/(4*n)
    def changed(h):
        return sum(k*max(w+l+h*(w-4*l) for w,l in opts) for opts,k in patterns.items())/(4*n)
    return min(map(changed,multipliers)),min(map(share,points))


def unrestricted(counts,plans,cells,bounds,frontier):
    """Independent check of the Pulse 2 barrier, without exact protections."""
    n = sum(counts.values())
    grouped = Counter()
    for rows,count in counts.items():
        grouped[tuple((row[0],row[2]) for row in rows)] += count
    maps,answers = {},{}
    for s in LENGTHS["original"]:
        scores = [sum(cells[c][i]["complete"] for c in SUITES[s]) for i in range(24)]
        patterns = Counter()
        for key,count in grouped.items():
            truth,reference = zip(*key,strict=True)
            if truth not in maps:
                group = [(t,None,None,None,None) for t in truth]
                maps[truth] = plans(group,"pulse",final_only=True)
            opts = set()
            for plan in maps[truth]:
                delta = [scores[y]-scores[g] for (_,y),g in zip(plan,reference,strict=True)]
                opts.add((sum(v>0 for v in delta),sum(v<0 for v in delta)))
            patterns[tuple(sorted(opts))] += count
        proof = bounds[s]["bound"]
        expected = {tuple(map(tuple,r["possible"])):r["menus"] for r in proof["patterns"]}
        require(patterns==expected,"different achievable win and loss counts")
        coverage,share = rational_limits(patterns,n)
        require(coverage==Fraction(*proof["ratio"]) and
                abs(float(share)-frontier["tradeoff"][s]["max_win_share_at_10"])<1e-10,
                "different coverage or share certificate")
        # A numerical search only suggests a rational tilt. The actual
        # inequality is checked by exact products for that positive rational.
        tilt = Fraction(exp(proof["exponent"])).limit_denominator(100)
        ten = integer_tail(patterns,n,tilt)
        def fraction(x):
            return [x.numerator,x.denominator]
        answers[s] = dict(max_changed_at_80=fraction(coverage),max_win_share_at_10=fraction(share),
                          tilt=fraction(tilt),independent_tail_at_most_10_to_minus=ten)
    require(sum(map(len,maps.values()))==frontier["distinct_maps"],"different number of maps")
    return answers


def projected(panel,counts,cells,paired):
    """Enumerate the actual buyers on all four placements without bootstrap."""
    records = []
    for s,fields in SUITES.items():
        inspected = s in LENGTHS["inspected"]
        buyer = "targeted" if inspected else ("pooled" if paired else "standard")
        m, = {r["groups"] for c in fields for r in cells[c]}
        n = 4*sum(counts.values())
        for b in (1,2):
            k = (2 if inspected else 4)+b
            for peer,z in (("guarded",b),("local",b+6)):
                wins = losses = recovered = 0
                family = Counter()
                for group,weight in counts.items():
                    for row in group:
                        a,c = row[k],row[z]
                        require(c!=0 or a==0,"lost an exact placement")
                        recovered += weight*(a==0 and c!=0)
                        delta = []
                        for name in fields:
                            d = cells[name][a]["complete"]-cells[name][c]["complete"]
                            family[name] += weight*d
                            delta.append(d)
                        wins += weight*(sum(delta)>0)
                        losses += weight*(sum(delta)<0)
                necessary = (min(family.values())>0 and 10*(wins+losses)>=n
                             and wins>=4*losses and 20*losses<=n)
                records.append(dict(suite=s,panel=panel,budget=b,buyer=buyer,peer=peer,wins=wins,
                             ties=n-wins-losses,losses=losses,recovered=recovered,
                             gains=dict(family),denominator=m*n,necessary_conditions=necessary))
    return records


def verify(run,placement,certificate,aux=None):
    paired = aux is None
    main = read(certificate)
    file = run/"receipt.json"
    stamp = digest(file)
    require(main["receipt"]==stamp and main["orientations"]==4 and main["scale"]==SCALE,
            "wrong study")
    digests = read(file)["sha256"]
    for name in ("start.json","tables.bin","scores.json.gz"):
        require(digest(run/name)==digests[name],"source mismatch")
    reference = (run/"tables.bin").read_bytes()[:476]
    plans = enumerate_plans(reference)
    cfg = read(run/"start.json")["config"]
    raw = gzip.decompress(placement.read_bytes())
    source = json.loads(gzip.decompress((run/"scores.json.gz").read_bytes()))
    if paired:
        first,n = cfg["first"],cfg["seeds"]
        require(main["placements"]==sha256(raw).hexdigest() and tuple(main["leaders"])==ORDER,
                "wrong orientation file or tie order")
        cells = source
        focus = main["panels"]["pulse"]["budgets"]["2"]
        bounds,trade = focus["suites"],focus["frontier"]
    else:
        first,n = cfg["seeds"][0],len(cfg["seeds"])
        ceiling,frontier = map(read,aux)
        require(ceiling["receipt"]==frontier["receipt"]==stamp and
                digest(placement)==main["placements"]==ceiling["placements"]==frontier["placements"],
                "different source menus")
        cells = {c:[r[c] for r in source] for suites in SUITES.values() for c in suites}
        bounds = ceiling["panels"]["pulse"]["2"]["suites"]
        trade = frontier["panels"]["pulse"]["2"]
    require(main["seeds"]==n,"unexpected public menu count")
    public = population(raw,n,first,2 if paired else 6)
    checks = {p:certify(p,public[p],plans,cells,main["panels"][p],paired) for p in WINDOWS}
    actual = [r for p in WINDOWS for r in projected(p,public[p],cells,paired)]
    pulse = unrestricted(public["pulse"],plans,cells,bounds,trade)
    return dict(receipt=stamp,placements=digest(placement),certificates=digest(certificate),
                menus=n,orientations=4,checks=checks,relaxed_pulse2=pulse,projected=actual)


def audit(root=ROOT):
    docs = root/"docs"
    runs = root/"runs"
    main = verify(runs/"v11",runs/"v11-placements.bin.gz",docs/"v11/joint.json",
                  (docs/"v11/ceiling.json",docs/"v11/frontier.json"))
    paired = verify(runs/"pooled",runs/"pooled-placements.bin.gz",docs/"pooled/bounds.json")
    return dict(format="counterpoint.dual.v1",checker=digest(Path(__file__)),main=main,paired=paired)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="save new evidence outside the archives")
    args = parser.parse_args()
    record = audit()
    if args.out:
        require(not args.out.resolve().is_relative_to(ROOT/"runs"),"protect sealed runs")
        with args.out.open("x",encoding="utf-8",newline="\n") as f:
            json.dump(record,f,indent=2)
            f.write("\n")
    else:
        require(record==read(ROOT/"docs/pooled/certificates.json"),"different upper certificates")
    for name in ("main","paired"):
        item = record[name]
        print(name,"verified",sum(r["verified"] for r in item["checks"].values()),
              "joint upper bounds and both Pulse 2 limits",flush=True)
