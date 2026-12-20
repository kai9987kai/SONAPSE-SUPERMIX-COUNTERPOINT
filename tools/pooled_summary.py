"""Read the matched follow-up with standard Python. Intervals come from the archive."""
import argparse
from collections import Counter
from gzip import decompress
from hashlib import sha256
import json
from pathlib import Path

from tools.sentinel_summary import PRIMARY,SUITES,require

BUYERS = ("pooled","targeted","standard","guarded","local","mean","balanced")
PEERS = ("guarded","local")


def progress(run):
    cfg = json.loads((run/"start.json").read_bytes())["config"]
    wanted = {str(s)+".bin.gz" for s in range(cfg["first"],cfg["first"]+cfg["seeds"],256)}
    blocks = {p.name for p in (run/"answers").glob("*.bin.gz")}
    names = [k for group in SUITES.values() for k in group]
    complete = sum((run/f"cases/{k}.bin.json").is_file() and
                   (run/f"cases/{k}.bin.gz").is_file() for k in names)
    return dict(devices=256*len(blocks & wanted),total=cfg["seeds"],extra_blocks=len(blocks-wanted),
                bound=(run/"acquisition.json").is_file(),variants=complete*cfg["pairs_per_family"],
                expected_variants=len(names)*cfg["pairs_per_family"],sealed=(run/"receipt.json").is_file())


def check_gate(doc,n):
    w,l = doc["wins"],doc["losses"]
    count = w+l
    gate = doc["gate"]
    low = doc["crossed95"][0]
    require(gate["informative"]==count and gate["win_share"]==(w/count if count else None),
            "different win share")
    tests = dict(family=min(doc["by_cell"].values())>0,crossed=low>0,coverage=10*count>=n,
                 share=count>0 and w*5>=4*count,win_lower=(gate["win_lower95"] or 0)>.5,
                 loss_upper=gate["loss_upper95"]<=.05)
    require(doc["failed"]==" ".join(k for k,v in tests.items() if not v)
            and gate["consistent"]==all(tests.values())
            and gate["strict"]==(tests["family"] and tests["crossed"] and w*5>=4*n),
            "different gate")


def outcome_counts(series):
    """Classify devices once across a set of comparisons. Preserve ties."""
    bins = Counter()
    for signs,n in series.items():
        win,loss = max(signs)>0,min(signs)<0
        bins["mixed" if win and loss else "win_only" if win else "loss_only" if loss else "all_tied"] += n
        bins["won_every"] += n*(min(signs)>0)
        bins["lost_every"] += n*(max(signs)<0)
    return {k:bins[k] for k in ("all_tied","win_only","loss_only","mixed","won_every","lost_every")}


def overlap(ids,scores,rows):
    """Count complete device profiles, preserving correlations across budgets and jobs."""
    profiles = Counter(ids[i:i+28] for i in range(0,len(ids),28))
    sums = {s:[sum(scores[c][i]["complete"] for c in cs) for i in range(24)]
            for s,cs in SUITES.items()}
    table = {(r["buyer"],r["peer"],r["suite"],r["panel"],r["budget"]):r for r in rows}
    result = []
    for kind,lengths in (("inspected",("long","short")),("original",("double","single"))):
        for buyer in BUYERS:
            if buyer in PEERS:
                continue
            for peer in PEERS:
                a,b = BUYERS.index(buyer),BUYERS.index(peer)
                joint = Counter()
                for profile,n in profiles.items():
                    outcome = []
                    for ix in range(0,28,7):
                        for suite in lengths:
                            v = sums[suite]
                            delta = v[profile[ix+a]]-v[profile[ix+b]]
                            outcome.append((delta>0)-(delta<0))
                    joint[tuple(outcome)] += n
                for i,p in enumerate(PRIMARY):
                    for j,s in enumerate(lengths):
                        for k in (1,2):
                            slot = 4*i+2*(k-1)+j
                            r = table[buyer,peer,s,p,k]
                            for sign,field in ((1,"wins"),(0,"ties"),(-1,"losses")):
                                require(sum(n for y,n in joint.items() if y[slot]==sign)==r[field],
                                        "different overlap margin")
                def report(ix):
                    counts = Counter()
                    for y,n in joint.items():
                        counts[tuple(y[i] for i in ix)] += n
                    return outcome_counts(counts)
                panels = {}
                for i,p in enumerate(PRIMARY):
                    offset = i*4
                    panels[p] = dict(both_lengths=report(range(offset,offset+4)))
                    for j,s in enumerate(lengths):
                        panels[p][s] = report((offset+j,offset+j+2))
                result.append(dict(workload=kind,buyer=buyer,peer=peer,
                                   all_eight=outcome_counts(joint),panels=panels))
    return result


def summarize(run,wanted_digest=None,with_overlap=False):
    record = (run/"receipt.json").read_bytes()
    stamp = sha256(record).hexdigest()
    require(not wanted_digest or stamp==wanted_digest,"unexpected paired receipt")
    files = json.loads(record)["sha256"]
    def blob(name):
        data = (run/name).read_bytes()
        require(sha256(data).hexdigest()==files[name],"modified "+name)
        return data
    start = json.loads(blob("start.json"))
    cfg = start["config"]
    n,m = cfg["seeds"],cfg["pairs_per_family"]
    require((start["mode"],n,m) in (("locked",65536,32768),("development",512,512)),"wrong study")
    training = json.loads(blob("training.json"))
    ids = blob("ids.bin")
    require(training["shape"]==[n,2,2,7] and tuple(training["panels"])==PRIMARY and
            tuple(training["arms"])==BUYERS and training["ids"]==files["ids.bin"]
            and len(ids)==n*28 and max(ids)<24,"wrong assignments")
    jobs = json.loads(blob("jobs.json"))
    results = json.loads(blob("results.json"))
    scores = json.loads(decompress(blob("scores.json.gz")))
    require(jobs["scored_variants"]==16*m and jobs["paired_jobs"]==8*m and
            set(scores)=={c for suite in SUITES.values() for c in suite},"incomplete jobs")
    for a,b in (("long","double"),("short","single")):
        for x,y in zip(SUITES[a],SUITES[b],strict=True):
            require(len(scores[x])==len(scores[y])==24 and scores[x][0]["complete"]==m
                    and all(c["groups"]==d["groups"]==m and 0<=c["complete"]<=d["complete"]<=m
                            for c,d in zip(scores[x],scores[y])),"unmatched inspection results")
    pairs = {}
    rows = []
    decisions = {}
    for s,cells in SUITES.items():
        suite = results[s]
        inspected = s in ("long","short")
        kind,focus = ("inspected","targeted") if inspected else ("original","pooled")
        counts = decisions.setdefault(kind,{})
        require(suite["focus"]==focus and tuple(suite["cells"])==cells and suite["pairs"]==4*m,
                "wrong crossover definition")
        exact = {c:[item["complete"] for item in scores[c]] for c in cells}
        sums = list(map(sum,zip(*exact.values(),strict=True)))
        for j,p in enumerate(PRIMARY):
            for k in (1,2):
                panel = suite["panels"][p][str(k)]
                indices = {a:ids[(2*j+k-1)*7+i::28] for i,a in enumerate(BUYERS)}
                accuracy = {a:sum(v.count(t)*sums[t] for t in range(24))/(4*n*m)
                            for a,v in indices.items()}
                require(panel["accuracy"]==accuracy,"different absolute scores")
                contrasts = panel["contrasts"]
                wanted = {a+"-"+b for a in BUYERS for b in BUYERS if a!=b and (a==focus or b in PEERS)}
                require(contrasts.keys()==wanted,"missing comparisons")
                for key,doc in contrasts.items():
                    buyer,peer = key.split("-")
                    label = p,k,buyer,peer
                    if label not in pairs:
                        pairs[label] = Counter(zip(indices[buyer],indices[peer],strict=True))
                    hist = pairs[label]
                    w = sum(q for (a,b),q in hist.items() if sums[a]>sums[b])
                    l = sum(q for (a,b),q in hist.items() if sums[a]<sums[b])
                    by = {c:sum(q*(v[a]-v[b]) for (a,b),q in hist.items())/(n*m)
                          for c,v in exact.items()}
                    gain = sum(by.values())/4
                    gained = sum(q for (a,b),q in hist.items() if a==0 and b!=0)
                    lost = sum(q for (a,b),q in hist.items() if a!=0 and b==0)
                    require(doc["by_cell"]==by and doc["gain"]==gain and
                            (doc["targeted"],doc["baseline"])==(accuracy[buyer],accuracy[peer]) and
                            (doc["wins"],doc["ties"],doc["losses"])==(w,n-w-l,l) and
                            (doc["extra_exact"],doc["lost_exact"])==(gained,lost),"different scores")
                    check_gate(doc,n)
                    outcome = doc["gate"]
                    if buyer==focus and peer in PEERS:
                        r = counts.setdefault(peer,dict(passed=0,strict=0,positive=0,required=8))
                        r["positive"] += gain>0
                        r["passed"] += outcome["consistent"]
                        r["strict"] += outcome["strict"]
                    rows.append(dict(suite=s,panel=p,budget=k,buyer=buyer,peer=peer,focal=buyer==focus,
                                     wins=w,ties=n-w-l,losses=l,gain=gain,crossed=doc["crossed95"],
                                     passed=outcome["consistent"],failed=doc["failed"]))
    require(decisions==json.loads(blob("decisions.json")) and len(rows)==256,"different decisions")
    result = dict(receipt=stamp,mode=start["mode"],seeds=n,pairs=m*8,variants=m*16,checks=decisions,
                  comparisons=len(rows),rows=rows)
    if with_overlap:
        result["overlap"] = overlap(ids,scores,rows)
    return result


def lines(data,peer,buyer=None):
    yield f"Follow-up / {data['seeds']:,} seeds / {data['pairs']:,} pairs / {data['variants']:,} variants"
    for mode,name in (("original","Pooled"),("inspected","Targeted")):
        v = data["checks"][mode][peer]
        yield f"{name} on {mode} jobs vs {peer.title()}   {v['passed']}/8 consistent   {v['strict']}/8 strict"
    yield "Workload   Panel    B    Buyer      Gain pp    Crossed 95% pp     Win/tie/loss        Result"
    for row in data["rows"]:
        if row["peer"]!=peer or (row["buyer"]!=buyer if buyer else not row["focal"]):
            continue
        values = "/".join(str(row[k]) for k in ("wins","ties","losses"))
        lo,hi = row["crossed"]
        yield (f"{row['suite']:9} {row['panel']:8} {row['budget']} {row['buyer']:9} {100*row['gain']:+7.3f} "
               f"{100*lo:8.3f} to {100*hi:7.3f} {values:>19}  {row['failed'] or 'passed'}")
    if "overlap" in data:
        yield "Unique devices. Counts partition the seeds. Won every is a subset of only wins."
        yield "Workload    Buyer     Checks            Tied all  Only wins  Only losses  Both  Won every"
        for r in data["overlap"]:
            if r["peer"]!=peer or r["buyer"]!=(buyer or ("targeted" if r["workload"]=="inspected" else "pooled")):
                continue
            def line(label,v):
                return (f"{r['workload']:11} {r['buyer']:9} {label:18} {v['all_tied']:8} "
                        f"{v['win_only']:10} {v['loss_only']:12} {v['mixed']:5} {v['won_every']:10}")
            yield line("all 8",r["all_eight"])
            for name,checks in r["panels"].items():
                for suite,value in checks.items():
                    label = "both" if suite=="both_lengths" else suite
                    yield line(name+" "+label,value)
    yield "Receipt SHA-256 "+data["receipt"]


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/pooled"))
    parser.add_argument("--peer",choices=PEERS,default="guarded")
    parser.add_argument("--buyer",choices=[a for a in BUYERS if a not in PEERS])
    parser.add_argument("--json",action="store_true")
    parser.add_argument("--overlap",action="store_true",help="unique devices across both budgets and lengths")
    parser.add_argument("--sha256")
    parser.add_argument("--progress",action="store_true",help="counts only, without scores")
    args = parser.parse_args()
    if args.progress:
        if args.sha256 or args.buyer or args.overlap:
            parser.error("buyer, receipt and overlap require a results summary")
        print(json.dumps(progress(args.run)))
    else:
        data = summarize(args.run,args.sha256,args.overlap)
        print(json.dumps(data) if args.json else "\n".join(lines(data,args.peer,args.buyer)))
