"""Reconstruct the V10 portable results, comparisons and counterexamples."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

from challenge.domain import EVENTS
from counterpoint.io import digest, read, unpack
from frontier.campaign import check
from balance.cohort import CELLS, PRIMARY, REPLICATION


def binding_report(run,details):
    """Descriptive breakdown for all four-command permutations, never a gate."""
    by_seed = defaultdict(list)
    for row in details:
        by_seed[row[2]].append(row)
    groups = defaultdict(list)
    for seed,records in by_seed.items():
        logs = unpack(run/seed/"labels.json.gz")
        for row in records:
            key = logs[row[0]]["bindings"]
            names = tuple(EVENTS[key[i]] for i in (4,5,6,8))
            groups[row[0],int(row[1]),names].append(row)
    for (panel,budget,names),rows in sorted(groups.items()):
        gaps = [r[6] for r in rows]
        total = sum(r[5] for r in rows)
        yield [panel,budget,*names,len(rows),sum(r[3] for r in rows)/total,
               sum(r[4] for r in rows)/total,sum(gaps)/total,
               sum(x>0 for x in gaps),gaps.count(0),sum(x<0 for x in gaps),
               sum(r[7] for r in rows),sum(r[8] for r in rows)]


def report(run,out):
    if out.resolve().is_relative_to(run.resolve()):
        raise ValueError("report must stay outside the archive")
    check(run)
    header = read(run/"start.json")
    cfg = header["config"]
    if header["mode"]!="locked" or cfg["version"]!=10:
        raise ValueError("expected V10 locked run")
    ids = read(run/"ids.json")
    scores = unpack(run/"scores.json.gz")
    products = read(run/"products.json")
    comparisons = read(run/"contrast.json")
    replication = read(run/"replication-contrast.json")
    n = cfg["locked"]["n"]
    seeds = list(map(str,cfg["seeds"]))
    # Retain only the 3 cost totals, avoiding 1.72 million nested dictionaries.
    costs = defaultdict(lambda: [0,0,0])
    for s in seeds:
        for p,budgets in unpack(run/s/"costs.json.gz").items():
            for b,methods in budgets.items():
                for a,row in methods.items():
                    dest = costs[p,b,a]
                    if row["labels"]!=cfg["panels"][p]["common"]+2*int(b):
                        raise ValueError("unexpected label count")
                    dest[0] += 1
                    dest[1] += row["ticks"]
                    dest[2] += row["unique"]
    curves,pairs,witnesses,details = [],[],[],[]
    for p,methods in cfg["panels"].items():
        arms = methods["arms"]
        for b in map(str,cfg["budgets"]):
            counts = {}
            exact = {}
            for a in arms:
                ix = [ids[p][s][b][a] for s in seeds]
                exact[a] = [int(not products[i]["witness"]) for i in ix]
                counts[a] = [sum(scores[i][c]["complete"] for c in PRIMARY) for i in ix]
                terminal = sum(scores[i][c]["successes"] for i in ix for c in PRIMARY)
                by_cell = [sum(scores[i][c]["complete"] for i in ix)/(n*len(ix)) for c in CELLS]
                total = n*len(ix)*len(PRIMARY)
                cost = methods["common"]+2*int(b)
                observed,ticks,unique = costs[p,b,a]
                if observed!=len(ix):
                    raise ValueError("missing costs")
                means = [ticks/observed,unique/observed]
                curves.append([p,b,a,cost,*means,len(ix),sum(exact[a]),sum(counts[a]),terminal,total,
                               sum(counts[a])/total,*by_cell])
                if a=="targeted":
                    for s,i in zip(seeds,ix):
                        witness = products[i]["witness"]
                        if witness:
                            witnesses.append([p,b,s,len(witness)," ".join(EVENTS[x] for x in witness)])
                    continue
                d = [x-y for x,y in zip(counts["targeted"],counts[a])]
                def wtl(v):
                    return [sum(x>0 for x in v),v.count(0),sum(x<0 for x in v)]
                w,t,l = wtl(d)
                eq = wtl([x-y for x,y in zip(exact["targeted"],exact[a])])
                ci = [""]*6
                if b in comparisons[p]:
                    r = comparisons[p][b][a]
                    if [w,t,l] != [r[k] for k in ("wins","ties","losses")] or r["gain"]!=sum(d)/total:
                        raise ValueError("score disagreement")
                    ci = r["crossed95"]+r["ci95"]+r["seed95"]
                pairs.append([p,b,a,sum(d)/total,w,t,l,*ci,*eq," ".join(s for s,x in zip(seeds,d) if x<0)])
                if a=="local":
                    for i,s in enumerate(seeds):
                        details.append([p,b,s,counts["targeted"][i],counts[a][i],n*len(PRIMARY),
                                        d[i],exact["targeted"][i],exact[a][i]])
    out.mkdir(parents=True,exist_ok=True)
    def emit(file,headers,rows):
        with (out/file).open("w",newline="",encoding="utf-8") as f:
            writer = csv.writer(f,lineterminator="\n")
            writer.writerow(headers)
            writer.writerows(rows)
    emit("curve.csv",["panel","budget","method","labels","mean_input_ticks","mean_unique_words",
                      "seeds","exact","clean_pairs","both_final","seed_pair_count",
                      "clean_fraction",*CELLS],curves)
    emit("comparisons.csv",["panel","budget","peer","targeted_minus_peer","wins","ties","losses",
                            "crossed025","crossed975","layout025","layout975","seed025","seed975",
                            "exact_wins","exact_ties","exact_losses","losing_seeds"],pairs)
    emit("local.csv",["panel","budget","seed","targeted","local","pairs","difference",
                        "targeted_exact","local_exact"],details)
    emit("bindings.csv",["panel","budget","ARM","CANCEL","SWAP","IDLE","seeds",
                         "targeted","local","gain","wins","ties","losses",
                         "targeted_exact","local_exact"],binding_report(run,details))
    emit("witnesses.csv",["panel","budget","seed","length","shortest_disagreement"],witnesses)
    checks = []
    for suite,records,prefix in (("two-jobs",comparisons,""),("replication",replication,"replication-")):
        decisions = read(run/(prefix+"decision.json"))
        cells = PRIMARY if not prefix else REPLICATION
        for panel,by_budget in records.items():
            for budget,peers in by_budget.items():
                for arm,row in peers.items():
                    g = decisions[panel]["gates"][budget][arm]
                    checks.append([suite,panel,budget,arm,row["targeted"],row["baseline"],row["gain"],
                                   *row["crossed95"],min(row["by_cell"][c] for c in cells),
                                   row["wins"],row["ties"],row["losses"],
                                   *(g[k] for k in ("informative","win_share","win_lower95","loss_upper95",
                                                   "consistent","strict"))])
    emit("consistency.csv",["suite","panel","budget","peer","targeted","control","gain","crossed025",
                           "crossed975","minimum_family_gain","wins","ties","losses","changed",
                           "win_share","win_lower95","loss_upper95","consistent","strict"],checks)
    print("Reconstructed",len(curves),"scores,",len(pairs),"comparisons and",len(witnesses),
          "Targeted witnesses from",digest(run/"receipt.json"))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v10"))
    parser.add_argument("--out",type=Path,default=Path("build/v10-report"))
    args = parser.parse_args()
    report(args.run,args.out)
