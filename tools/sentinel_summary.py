"""Read the core comparisons with Guarded or Local in a sealed V11 study, without NumPy.

This is a partial check of selected files and primary-schedule counts. Use
python -m sentinel verify for the complete replay and paired intervals.
"""
import argparse
from gzip import decompress
from hashlib import sha256
import json
from pathlib import Path

SUITES = {"long":("dispatch","interlock","amend","unfilled"),
          "short":("ticket","release","rewrite","absent"),
          "double":("parcel","switch","overwrite","blank"),
          "single":("curtain","hinge","fuse","phantom")}
ARMS = ("targeted","guarded","balanced","standard","mean","local","myopic","peak","entropy","random")
PRIMARY = ("pulse","blackout")


def require(value,message):
    if not value:
        raise ValueError(message)


def progress(run):
    """Read checkpoint names and the public design. Never open unsealed scores."""
    start = json.loads((run/"start.json").read_bytes())
    cfg = start["config"]
    mode = start["mode"]
    require(cfg["version"]==11 and mode in ("locked","development"),"unexpected run")
    seeds = {f"{s}.json.gz" for s in cfg["seeds"]}
    present = {x.name for x in (run/"seeds").glob("*.json.gz")}
    if mode=="development":
        n = cfg["development"]["n"]
        blocks = {"pilot-history":34*n}
        blocks.update({"pilot-"+c:n for s in ("long","short") for c in SUITES[s]})
    else:
        policy = cfg["locked"]
        blocks = {"prior-"+str(i):34*policy["history_n"] for i in range(policy["history_blocks"])}
        blocks.update({f"{c}-{i}":32**3 for s in ("long","short") for c in SUITES[s]
                       for i in range(policy["crossings"])})
    ready = {key for key in blocks if (run/"inputs"/(key+".audit.json")).is_file()}
    scored = {key for key in ready if (run/"cases"/(key+".bin.json")).is_file()
              and (run/"cases"/(key+".bin.gz")).is_file()}
    reports = sum((run/(s+"-decision.json")).is_file() for s in SUITES)
    sealed = (run/"receipt.json").is_file()
    if sealed:
        stage = "receipt written"
    elif reports==len(SUITES):
        stage = "building receipt"
    elif (run/"scores.json.gz").is_file():
        stage = "paired inference"
    elif len(scored)==len(blocks):
        stage = "checking history separation"
    elif (run/"selection.json").is_file():
        stage = "generating or scoring cases"
    elif (run/"training.json.gz").is_file():
        stage = "history indexing and validation"
    elif seeds<=present:
        stage = "consolidating seed checkpoints"
    else:
        stage = "training"
    return dict(mode=mode,stage=stage,completed_seeds=len(seeds & present),seeds=len(seeds),
                extra_seeds=len(present-seeds),input_pairs=sum(blocks[s] for s in ready),
                scored_pairs=sum(blocks[s] for s in scored),pairs=sum(blocks.values()),
                completed_shards=len(scored),shards=len(blocks),reports=reports,
                next_shard=next((s for s in blocks if s not in scored),None),sealed=sealed)


def progress_lines(data):
    yield f"V11 {data['mode']} / {data['stage']}"
    yield (f"Seed checkpoints {data['completed_seeds']:,}/{data['seeds']:,}   "
           f"Pair blocks {data['completed_shards']}/{data['shards']}   Suite reports {data['reports']}/4")
    yield (f"Inputs {data['input_pairs']:,}   Scored {data['scored_pairs']:,}/{data['pairs']:,} "
           f"({data['scored_pairs']/data['pairs']:.1%} of pairs)")
    if data["next_shard"]:
        yield "First unfinished block   "+data["next_shard"]
    if data["extra_seeds"]:
        yield "Unexpected seed checkpoint files   "+str(data["extra_seeds"])
    yield "File counts only. This does not check the process, verify the seal or expose scores."


def summarize(run, peer="guarded", all_panels=False, wanted_digest=None):
    raw = (run/"receipt.json").read_bytes()
    stamp = sha256(raw).hexdigest()
    if wanted_digest and stamp!=wanted_digest:
        raise ValueError("wrong receipt digest")
    files = json.loads(raw)["sha256"]

    def blob(name):
        data = (run/name).read_bytes()
        require(sha256(data).hexdigest()==files[name],"changed file "+name)
        return data

    def read(name):
        raw = blob(name)
        return json.loads(decompress(raw) if name.endswith(".gz") else raw)

    start = read("start.json")
    cfg = start["config"]
    n = len(cfg["seeds"])
    panels = tuple(cfg["panels"])
    budgets = cfg["budgets"]
    require(cfg["version"]==11 and start["mode"] in ("locked","development") and
            all(tuple(x["arms"])==ARMS for x in cfg["panels"].values()) and
            budgets==[1,2,4,8] and len(panels)==17 and cfg["focal"]==[1,2],"unexpected protocol")
    IDs = blob("ids.bin")
    stride = len(panels)*4*len(ARMS)
    require(len(IDs)==n*stride and max(IDs)<24,"bad controller assignments")
    inputs = read("inputs.json")
    scores = read("scores.json.gz")
    require(len(scores)==24 and len(inputs["counts"])==42,"missing task counts")

    def get_ids(p,b,arm):
        offset = (panels.index(p)*4+budgets.index(b))*len(ARMS)+ARMS.index(arm)
        return IDs[offset::stride]

    data = dict(receipt=stamp,mode=start["mode"],peer=peer,seeds=n,pairs=inputs["groups"],
                histories=inputs["episodes"],reference_ticks=inputs["ticks"],checks={},rows=[])
    for s,families in SUITES.items():
        doc = read(f"{s}-contrast.json.gz")
        decisions = read(f"{s}-decision.json")
        subject = "targeted" if s in ("long","short") else "standard"
        key = subject+"-"+peer
        require(doc["focus"]==subject and tuple(doc["families"])==families,"wrong focus")
        cases = sum(inputs["counts"][c] for c in families)
        require(cases==doc["cases"],"missing group")
        totals = [sum(v[c]["complete"] for c in families) for v in scores]
        for p in panels if all_panels else PRIMARY:
            verdict = decisions[p]
            for b in (1,2):
                stat = doc["panels"][p][str(b)][key]
                gate = verdict["gates"][str(b)][key]
                left = get_ids(p,b,subject)
                right = get_ids(p,b,peer)
                a,z = [totals[i] for i in left],[totals[i] for i in right]
                w = sum(x>y for x,y in zip(a,z,strict=True))
                l = sum(x<y for x,y in zip(a,z,strict=True))
                gap = (sum(a)-sum(z))/(n*cases)
                require((w,n-w-l,l)==(stat["wins"],stat["ties"],stat["losses"]) and
                        gap==stat["gain"] and sum(a)/(n*cases)==stat["targeted"] and
                        sum(z)/(n*cases)==stat["baseline"],"unmatched paired scores")
                hist = [left.count(i)-right.count(i) for i in range(24)]
                by = {c:sum(h*v[c]["complete"] for h,v in zip(hist,scores,strict=True))
                      /(n*inputs["counts"][c]) for c in families}
                require(all(stat["by_cell"][c]==value for c,value in by.items()),"wrong family impact")
                good = (min(by.values())>0 and stat["crossed95"][0]>0 and 10*(w+l)>=n and
                        w>=4*l and gate["win_lower95"]>.5 and gate["loss_upper95"]<=.05)
                require(good==gate["consistent"] and w+l==gate["informative"],"wrong gate")
                data["rows"].append(dict(suite=s,subject=subject,panel=p,budget=b,
                    candidate=stat["targeted"],comparator=stat["baseline"],gain=gap,
                    crossed=stat["crossed95"],by_family=by,wins=w,ties=n-w-l,losses=l,
                    win_share=gate["win_share"],consistent=good,strict=gate["strict"],
                    promotion=verdict["promotion"]))
    for label,workloads in (("inspected",("long","short")),("original",("double","single"))):
        primary = [r for r in data["rows"] if r["suite"] in workloads and r["panel"] in PRIMARY]
        require(len(primary)==8,"missing required test")
        data["checks"][label] = dict(passed=sum(r["consistent"] for r in primary),required=8,
                                      strict=sum(r["strict"] for r in primary),
                                      promoted=all(r["promotion"] for r in primary))
    return data


def lines(data):
    peer = data["peer"].title()
    yield f"V11 {data['mode']} / {data['seeds']:,} seeds / {data['pairs']:,} pairs / {peer}"
    for key,r in data["checks"].items():
        yield (f"{key.title()}  {r['passed']}/8 consistent, {r['strict']}/8 strict, "
               "registered promotion across both suites and schedules "+("passed" if r["promoted"] else "missed"))
    yield ""
    yield f"{'Jobs':7} {'Schedule':9} B {'Buyer':>8} {peer:>8}  Gain pp      Crossed 95% pp       Win/tie/loss    Result"
    for row in data["rows"]:
        lo,hi = row["crossed"]
        tally = "/".join(str(row[k]) for k in ("wins","ties","losses"))
        yield (f"{row['suite']:7} {row['panel']:9} {row['budget']} {row['candidate']:8.3%} "
               f"{row['comparator']:8.3%} {100*row['gain']:+8.3f}  {100*lo:+8.3f} to {100*hi:+8.3f} "
               f"{tally:>17}   {'pass' if row['consistent'] else 'miss'}")
    yield "Buyer = Targeted on long and short, Standard on double and single."
    yield "Receipt SHA-256 "+data["receipt"]


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v11"))
    parser.add_argument("--peer",choices=("guarded","local","balanced","mean","myopic","peak","entropy","random"),
                        default="guarded")
    parser.add_argument("--all",action="store_true",help="show all 17 schedules")
    parser.add_argument("--sha256",help="check a trusted run receipt digest")
    parser.add_argument("--json",action="store_true")
    parser.add_argument("--progress",action="store_true",help="Show counts without reading any results")
    args = parser.parse_args()
    if args.progress and (args.all or args.sha256):
        parser.error("Use --all or --sha256 with a results summary")
    evidence = progress(args.run) if args.progress else summarize(args.run,args.peer,args.all,args.sha256)
    show = progress_lines if args.progress else lines
    print(json.dumps(evidence,indent=2) if args.json else "\n".join(show(evidence)))
