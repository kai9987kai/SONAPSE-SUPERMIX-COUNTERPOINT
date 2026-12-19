"""Reconstruct the V6 portable results, comparisons and counterexamples."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

from challenge.domain import EVENTS
from counterpoint.io import digest, read, unpack
from frontier.campaign import check
from horizon.cohort import CELLS, PRIMARY


def binding_report(run,details):
    """Descriptive breakdown for all four-command permutations, never a gate."""
    by_seed = defaultdict(list)
    for row in details:
        if row[0] in ("shuffled","cold"):
            by_seed[row[2]].append(row)
    groups = defaultdict(list)
    for seed,records in by_seed.items():
        logs = unpack(run/seed/"labels.json.gz")
        key = logs["shuffled"]["bindings"]
        if key != logs["cold"]["bindings"]:
            raise ValueError("device key changed between stress tests")
        names = tuple(EVENTS[key[i]] for i in (4,5,6,8))
        for row in records:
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
    if header["mode"]!="locked" or cfg["version"]!=6:
        raise ValueError("expected V6 locked run")
    ids = read(run/"ids.json")
    scores = unpack(run/"scores.json.gz")
    products = read(run/"products.json")
    comparisons = read(run/"contrast.json")
    n = cfg["locked"]["n"]
    seeds = list(map(str,cfg["seeds"]))
    costs = {s:read(run/s/"costs.json") for s in seeds}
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
                if {costs[s][p][b][a]["labels"] for s in seeds}!={cost}:
                    raise ValueError("unexpected label count")
                means = [sum(costs[s][p][b][a][k] for s in seeds)/len(ix) for k in ("ticks","unique")]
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
                if a=="entropy":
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
    emit("entropy.csv",["panel","budget","seed","targeted","entropy","pairs","difference",
                        "targeted_exact","entropy_exact"],details)
    emit("bindings.csv",["panel","budget","ARM","CANCEL","SWAP","IDLE","seeds",
                         "targeted","entropy","gain","wins","ties","losses",
                         "targeted_exact","entropy_exact"],binding_report(run,details))
    emit("witnesses.csv",["panel","budget","seed","length","shortest_disagreement"],witnesses)
    print("Reconstructed",len(curves),"scores,",len(pairs),"comparisons and",len(witnesses),
          "Targeted witnesses from",digest(run/"receipt.json"))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v6"))
    parser.add_argument("--out",type=Path,default=Path("build/v6-report"))
    args = parser.parse_args()
    report(args.run,args.out)
