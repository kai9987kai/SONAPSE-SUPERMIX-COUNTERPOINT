"""Rebuild the portable low-budget evidence tables from a sealed V4 campaign."""
import argparse
import csv
from pathlib import Path

from challenge.domain import EVENTS
from counterpoint.io import digest, read, unpack
from focus.cohort import CELLS, PRIMARY
from frontier.campaign import check


def report(run, out):
    if out.resolve().is_relative_to(run.resolve()):
        raise ValueError("write reports outside the evidence archive")
    check(run)
    start = read(run/"start.json")
    cfg = start["config"]
    if cfg["version"] != 4 or start["mode"] != "locked":
        raise ValueError("expected the sealed V4 test")
    scores = unpack(run/"scores.json.gz")
    products = read(run/"products.json")
    contrast = read(run/"contrast.json")
    costs = {s:read(run/s/"costs.json") for s in scores}
    n = cfg["locked"]["n"]
    seeds = list(scores)
    raw = []
    comparisons = []
    failures = []
    for b in map(str,cfg["budgets"]):
        arms = cfg["arms"]
        hits = {a:[sum(scores[s][b][a][c]["complete"] for c in PRIMARY)
                   for s in seeds] for a in arms}
        for s in seeds:
            witness = products[s][b]["targeted"]["witness"]
            if witness:
                failures.append([b, s, len(witness), " ".join(EVENTS[x] for x in witness)])
        for a in arms:
            labels = {costs[s][b][a]["labels"] for s in seeds}
            if labels != {153+2*int(b)}:
                raise ValueError("unexpected label cost")
            total = len(seeds)*len(PRIMARY)*n
            terminal = sum(scores[s][b][a][c]["successes"] for s in seeds for c in PRIMARY)
            exact = sum(products[s][b][a]["witness"] == [] for s in seeds)
            means = [sum(costs[s][b][a][k] for s in seeds)/len(seeds) for k in ("ticks","unique")]
            by_cell = [sum(scores[s][b][a][c]["complete"] for s in seeds)/(n*len(seeds))
                       for c in CELLS]
            raw.append([b,a,labels.pop(),*means,len(seeds),exact,sum(hits[a]),terminal,total,
                        sum(hits[a])/total,*by_cell])
            if a == "targeted":
                continue
            diffs = [x-y for x,y in zip(hits["targeted"],hits[a])]
            gap = sum(diffs)/total
            counts = [sum(d>0 for d in diffs), diffs.count(0), sum(d<0 for d in diffs)]
            ci = [""]*6
            if b in contrast:
                result = contrast[b][a]
                if gap != result["gain"] or counts != [result[k] for k in ("wins","ties","losses")]:
                    raise ValueError("contrast mismatch")
                ci = result["crossed95"]+result["ci95"]+result["seed95"]
            comparisons.append([b,a,gap,*counts,*ci," ".join(s for s,d in zip(seeds,diffs) if d<0)])

    out.mkdir(parents=True,exist_ok=True)
    def emit(file, headers, rows):
        with (out/file).open("w",encoding="utf-8",newline="") as handle:
            writer = csv.writer(handle,lineterminator="\n")
            writer.writerow(headers)
            writer.writerows(rows)
    emit("curve.csv",["budget","method","labels","mean_input_ticks","mean_unique_words",
                      "seeds","exact","clean_pairs","both_final","seed_pair_count",
                      "clean_fraction",*CELLS],raw)
    emit("comparisons.csv",["budget","peer","targeted_minus_peer","wins","ties","losses",
                            "crossed025","crossed975","layout025","layout975","seed025",
                            "seed975","losing_seeds"],comparisons)
    emit("witnesses.csv",["budget","seed","length","shortest_disagreement"],failures)
    print("Reconstructed",len(raw),"scores,",len(comparisons),"comparisons and",len(failures),
          "Targeted witnesses from",digest(run/"receipt.json"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,default=Path("runs/v4"))
    p.add_argument("--out",type=Path,default=Path("build/v4-report"))
    args = p.parse_args()
    report(args.run,args.out)
