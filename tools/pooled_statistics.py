"""Reconstruct crossover inputs and inferential decisions without the fitted buyer."""
from collections import Counter
from functools import lru_cache
import gzip
from hashlib import sha256
from itertools import chain
from math import comb, exp, log, log1p

import numpy as np

from tools import sentinel_inputs as inputs
from tools.audit_pooled import (ROOT, BUYERS, ORDER, PAIRS, PANELS, SUITES, read, check, digest)
from tools.audit_pinpoint import compare


def prior_words():
    """Walk historical case archives without running a new generator."""
    for k in range(2,11):
        folder = ROOT/f"runs/v{k}"
        seal = read(folder/"receipt.json")["sha256"]
        for split in ("development","validation","locked"):
            path = folder/(split+".json.gz")
            check(digest(path)==seal[path.name],"prior case file changed")
            for group in inputs.groups(path):
                yield from inputs.constituents(group)
    for name in ("v11-dev","v11","pooled-dev"):
        folder = ROOT/"runs"/name
        for key,value in read(folder/"receipt.json")["sha256"].items():
            if key.startswith("inputs/") and key.endswith(".json.gz"):
                path = folder/key
                check(digest(path)==value,"earlier input digest")
                for group in inputs.groups(path):
                    if name!="pooled-dev" or group["cell"] in inputs.CHECKS:
                        yield from inputs.constituents(group)
                    elif group["cell"] in SUITES["double"]:
                        yield from map(bytes,group["words"])
        print("Compared to",name,flush=True)


def disjoint(new,words):
    count = 0
    buf = bytearray()
    for w in chain(words,(None,)):
        if w is not None:
            buf.extend(sha256(w).digest())
        if w is None or len(buf)>=1048576:
            part = np.frombuffer(buf,"V32")
            at = new.searchsorted(part).clip(max=len(new)-1)
            check(not (new[at]==part).any(),"prior episode or job reused")
            count += len(part)
            buf = bytearray()
    return count


def jobs(run,cfg,dev):
    info = read(run/"jobs.json")
    count = cfg["pairs_per_family"]
    check(info["paired_jobs"]==8*count and info["scored_variants"]==16*count,"crossover totals")
    registry = inputs.History()
    report = {}
    for name,bare in PAIRS:
        blocks = info["blocks"]
        path = run/"inputs"/(name+".json.gz")
        nopath = run/"inputs"/(bare+".json.gz")
        registry.seen.clear()
        items = list(inputs.groups(path))
        alias = "unknown" if name in ("unfilled","absent") else name
        cases = inputs.dataset((dict(g,cell=alias) for g in items),count,(alias,),registry)
        crossings = inputs.inspections(name,items,cases,registry)
        checked_ticks = original_ticks = 0
        for i,(a,b) in enumerate(zip(items,inputs.groups(nopath),strict=True)):
            check(a["index"]==b["index"]==i and a["delay"]==b["delay"] and
                  a["cell"]==name and b["cell"]==bare,"different paired layout")
            for left,right in zip(a["words"],b["words"],strict=True):
                parts = bytes(left).split(b"\x0c")
                off = bytes(right)
                check(b"\x0c".join(parts[:-3]+parts[-1:])==off,"job changed under inspection")
                checked_ticks += len(left)
                original_ticks += len(right)
                if bare in SUITES["double"]:
                    check(off not in registry,"repeated predecessor and tail")
                    registry.add(off)
        check(crossings==count and checked_ticks>original_ticks,"missing inspection")
        for tag,file,ticks in ((name,path,checked_ticks),(bare,nopath,original_ticks)):
            row = blocks[tag]
            check(row["inputs"]==digest(file) and row["ticks"]==ticks and row["pairs"]==count,
                  "incorrect input record")
        report[name] = dict(paired=bare,crossings=crossings,checked_ticks=checked_ticks,
                            original_ticks=original_ticks)
        print("Validated",name,bare,count,"pairs",flush=True)
        del items,cases
    registry.seen.clear()
    fresh = np.frombuffer(registry.fresh,"V32")
    fresh.sort()
    check(len(fresh)==44*count and not (fresh[:-1]==fresh[1:]).any(),"duplicate words")
    # Both rehearsal corpora begin with RESET. History.add checks the opposite.
    previous = 0 if dev else disjoint(fresh,prior_words())+32768+524288
    evidence = dict(fresh_distinct=len(fresh),prior_entries=previous,sha256=sha256(fresh).hexdigest())
    check(evidence==info["history"],"separation receipt mismatch")
    return dict(history=evidence,files=report,matched=8*count,scored=16*count)


def outcomes(run,m):
    scores = read(run/"scores.json.gz")
    records = read(run/"jobs.json")["blocks"]
    out = {}
    for pair in PAIRS:
        for name in pair:
            path = run/"cases"/(name+".bin.gz")
            data = read(path.with_suffix(".json"))
            check(data["shape"]==[24,m,2,2] and data["sha256"]==digest(path) and
                  data["inputs"]==records[name]["inputs"] and
                  [s[name] for s in data["scores"]]==scores[name],"different first-error shard")
            raw = np.frombuffer(gzip.decompress(path.read_bytes()),"<u2").reshape(24,m,2,2)
            success = np.min(raw[...,1],axis=2).T==65535
            check(success[:,0].all() and success.sum(0).tolist()==[s["complete"] for s in scores[name]],
                  "pair indicators differ")
            out[name] = success.astype(np.int64)
            masks = (out[name]@(1<<np.arange(24,dtype=np.int64))).astype("<u4")
            check(sha256(masks).hexdigest()==records[name]["program_masks"],"wrong joint mask")
        check((out[pair[0]]<=out[pair[1]]).all(),"positive inspection reversal")
    return out


def group_profiles(ids):
    keys = Counter(map(bytes,ids.reshape(len(ids),-1)))
    order = sorted(keys)
    labels = np.frombuffer(b"".join(order),np.uint8).reshape(len(keys),-1)
    return labels,np.array([keys[k] for k in order],float)/len(ids)


def group_pairs(checked,original):
    # Little-endian integers pack each program's two scores in separate halves.
    rows = np.hstack((checked,original)).astype(np.uint8)
    keys = Counter(map(bytes,np.packbits(rows,axis=1,bitorder="little")))
    order = sorted(keys,key=lambda k:k[::-1])
    bits = np.frombuffer(b"".join(order),np.uint8).reshape(len(keys),6)
    values = np.unpackbits(bits,axis=1,bitorder="little")
    return values,np.array([keys[k] for k in order],float)/len(rows)


def draws(cfg,ids,observed):
    n,m,d = len(ids),cfg["pairs_per_family"],cfg["draws"]
    profiles,probs = group_profiles(ids)
    streams = np.random.SeedSequence(cfg["bootstrap_seed"]).spawn(9)
    seed_rng = np.random.default_rng(streams[0])
    families = [(np.random.default_rng(s),*group_pairs(observed[a],observed[b]))
                for (a,b),s in zip(PAIRS,streams[1:],strict=True)]
    # Sum the drawn scores by unique seed profile instead of contracting over
    # a production one-hot deployment tensor. Retain integer arithmetic.
    out = np.zeros((d,4,28),np.int64)
    for start in range(0,d,97):
        block = out[start:start+97]
        k = len(block)
        repeats = seed_rng.multinomial(n,probs,size=k)
        totals = np.zeros((k,4,24),np.int64)
        for i,(rng,values,prop) in enumerate(families):
            sample = rng.multinomial(m,prop,size=k)@values
            totals[:,i//4] += sample[:,:24]
            totals[:,2+i//4] += sample[:,24:]
        for j in range(4):
            block[:,j] = (totals[:,j,profiles]*repeats[:,:,None]).sum(axis=1)
    return out.reshape(d,4,2,2,7),len(profiles),[len(x[2]) for x in families]


@lru_cache(1024)
def lower(x,n):
    """Invert the one-sided binomial test by upper-tail summation at integer x."""
    if not x:
        return 0.
    if x==n:
        return .05**(1/n)
    lo,hi = 0.,x/n
    coeff = log(comb(n,x))
    for _ in range(52):
        p = (lo+hi)/2
        term = exp(coeff+x*log(p)+(n-x)*log1p(-p))
        prob = term
        for k in range(x,n):
            term *= (n-k)/(k+1)*(p/(1-p))
            prob += term
            if term<1e-18 or prob>.05:
                break
        if prob<.05:
            lo = p
        else:
            hi = p
    return (lo+hi)/2


def percentile(sorted_draws,q):
    a,b = divmod((len(sorted_draws)-1)*q,1000)
    return (int(sorted_draws[a])*(1000-b)+int(sorted_draws[min(a+1,len(sorted_draws)-1)])*b)/1000


def contrast(a,z,by_device,programs,replicates,cells,m):
    n = len(programs)
    by_cell = by_device[:,:,a]-by_device[:,:,z]
    delta = by_cell.sum(0)
    w,l = int((delta>0).sum()),int((delta<0).sum())
    d = w+l
    ordered = np.sort(replicates[:,a]-replicates[:,z])
    lo,hi = [percentile(ordered,q)/(n*4*m) for q in (25,975)]
    by = dict(zip(cells,(by_cell.sum(1)/(n*m)).tolist(),strict=True))
    upper = 1-lower(n-l,n)
    floor = lower(w,d) if d else None
    tests = dict(family=min(by.values())>0,crossed=lo>0,coverage=10*d>=n,
                 share=d>0 and 5*w>=4*d,win_lower=bool(floor and floor>.5),loss_upper=upper<=.05)
    failed = " ".join(k for k,v in tests.items() if not v)
    gate = dict(consistent=not failed,strict=tests["family"] and tests["crossed"] and 5*w>=4*n,
                informative=d,win_share=w/d if d else None,win_lower95=floor,loss_upper95=upper)
    exact = programs==0
    return dict(gain=float(delta.sum()/(n*4*m)),crossed95=[lo,hi],wins=w,losses=l,ties=n-d,
                by_cell=by,gate=gate,failed=failed,extra_exact=int((exact[:,a]&~exact[:,z]).sum()),
                lost_exact=int((exact[:,z]&~exact[:,a]).sum()))


def analysis(run,cfg,ids):
    m = cfg["pairs_per_family"]
    actual = read(run/"results.json")
    observations = outcomes(run,m)
    draws_by,count,sizes = draws(cfg,ids,observations)
    decisions = {}
    total = 0
    for i,name in enumerate(ORDER):
        suite = actual[name]
        header = "inspected" if i<2 else "original"
        summary = decisions.setdefault(header,{})
        focus = "targeted" if i<2 else "pooled"
        cells = SUITES[name]
        check(tuple(suite["cells"])==cells and suite["pairs"]==4*m and suite["focus"]==focus
              and set(suite["panels"])==set(PANELS),"wrong workload")
        clean = np.stack([observations[c].sum(0) for c in cells])
        for j,p in enumerate(PANELS):
            for k in range(2):
                row = suite["panels"][p][str(k+1)]
                programs = ids[:,j,k]
                raw = clean[:,programs]
                means = dict(zip(BUYERS,(raw.sum(axis=(0,1))/(len(ids)*4*m)).tolist(),strict=True))
                check(means==row["accuracy"],"accuracy disagreement")
                contrasts = {}
                for a,buyer in enumerate(BUYERS):
                    for z,peer in enumerate(BUYERS):
                        if a==z or (buyer!=focus and peer not in ("guarded","local")):
                            continue
                        item = contrast(a,z,raw,programs,draws_by[:,i,j,k],cells,m)
                        item.update(targeted=means[buyer],baseline=means[peer])
                        contrasts[buyer+"-"+peer] = item
                        if buyer in ("pooled","targeted","standard","mean") and peer in ("local","guarded"):
                            check(not item["lost_exact"],"exact deployment lost")
                        if buyer==focus and peer in ("local","guarded"):
                            tally = summary.setdefault(peer,dict(passed=0,strict=0,positive=0,required=8))
                            tally["positive"] += int(item["gain"]>0)
                            tally["passed"] += int(item["gate"]["consistent"])
                            tally["strict"] += int(item["gate"]["strict"])
                compare(row,dict(contrasts=contrasts),f"{name}/{p}/{k+1}")
                total += len(contrasts)
        print("Rebuilt",name,"intervals and pass conditions",flush=True)
    check(decisions==read(run/"decisions.json"),"different consistency totals")
    return dict(comparisons=total,replicates=cfg["draws"],profiles=count,
                distinct_joint_outcomes=sizes,decisions=decisions)
