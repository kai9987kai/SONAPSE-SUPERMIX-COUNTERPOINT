"""Read-only pending-edit diagnostics. Never query the teacher or fit a model."""
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from . import parity, verify_v2

ROOT = Path(__file__).resolve().parents[1]
SHIFTS = ("chain", "interrupt", "transfer")
CELLS = ("id", "unknown", *SHIFTS)
FAULTS = ("wrong_bit", "false_abstain", "false_commit", "early", "terminal",
          "query_a", "query_b", "query_xor")
T, P = "targeted", "predictive"


def load(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)


def require(test, message):
    if not test:
        raise ValueError(message)


def costs(ledger, arm, budget):
    # Saved paths are nested. Only include labels bought through this budget.
    extra = ledger["arms"][arm]["labels"][:2*budget]
    words = [bytes(w) for w, _ in ledger["common"] + extra]
    lengths = Counter(map(len, words))
    require(len(words) == 153 + 2*budget, "wrong number of replay labels")
    return {"charged_labels": len(words), "unique_words": len(set(words)),
            "queried_ticks": sum(map(len, words)),
            "word_lengths": " ".join(f"{k}x{v}" for k, v in sorted(lengths.items()))}


def errors(table, groups, records):
    """Attribute only the earliest visible action error per individual history."""
    by_cell = {c: Counter() for c in CELLS}
    completed = []
    for (cell, words), case in zip(groups, records, strict=True):
        counts = by_cell[cell]
        complete = True
        for (word, truth), (_, index) in zip(words, case, strict=True):
            if index == -1:
                continue
            complete = False
            state = 0
            for x in word[:index+1]:
                state, actual = table[state][x]
            expected = truth[index]
            require(0 < actual <= 3 and 0 < expected <= 3 and actual != expected,
                    "first error is inconsistent with program")
            category = "wrong_bit"
            if actual == 3:
                category = "false_abstain"
            elif expected == 3:
                category = "false_commit"
            counts[category] += 1
            counts["terminal" if index+1 == len(word) else "early"] += 1
            counts[("query_a", "query_b", "query_xor")[word[index]-9]] += 1
        if cell in SHIFTS:
            completed.append(complete)
    return by_cell, completed


def prepare(run):
    expected_files = load(run / "receipt.json")["sha256"]
    observed = {p.relative_to(run).as_posix(): parity.digest(p) for p in run.rglob("*")
                if p.is_file() and p.name != "receipt.json" and not p.name.endswith(".tmp")}
    require(observed == expected_files, "receipt inventory mismatch")
    header = load(run / "start.json")
    cfg = header["config"]
    require(header["mode"] == "locked" and cfg["version"] == 2, "expected sealed v2 run")
    scores, products = (load(run / file) for file in ("scores.json", "products.json"))
    ref = parity.cells((run / "reference.cpt").read_bytes())
    groups = [(g["cell"], [(w, parity.reference(ref, w)[1::2]) for w in g["words"]])
              for g in load(run / "locked.json.gz")]
    rows, hits = {}, {}
    for seed in cfg["seeds"]:
        ledger = load(run / str(seed) / "labels.json.gz")
        records = load(run / f"cases-{seed}.json.gz")
        for b in cfg["budgets"]:
            for arm, cells in scores[str(seed)][str(b)].items():
                data = (run / str(seed) / str(b) / f"{arm}.cpt").read_bytes()
                table = parity.cells(data)
                visited, witness = verify_v2.product(table)
                require(products[str(seed)][str(b)][arm] == {"visited":visited, "witness":witness},
                        "exact product disagrees")
                item = dict(seed=seed, arm=arm, budget=b, **costs(ledger, arm, b),
                            program_bytes=len(data), equivalent=int(not witness),
                            witness=" ".join(map(str, witness)), sha256=sha256(data).hexdigest())
                faults, flags = errors(table, groups, records[str(b)][arm])
                require(sum(flags) == sum(cells[c]["complete"] for c in SHIFTS),
                        "shifted complete-pair count mismatch")
                hits[seed, arm, b] = flags
                for cell in CELLS:
                    etypes = {"first_"+k: faults[cell][k] for k in FAULTS}
                    rows[seed, arm, b, cell] = dict(**item, cell=cell, **cells[cell], **etypes)
    return rows, hits, cfg


def markdown(run, rows, hits, cfg):
    seeds, budgets, primary = cfg["seeds"], cfg["budgets"], cfg["primary"]
    arms = list(dict.fromkeys(r["arm"] for r in rows.values()))

    def totals(arm, b, key, cells=SHIFTS):
        return sum(rows[s, arm, b, c][key] for s in seeds for c in cells)

    def rate(arm, b, cells=SHIFTS, key="complete"):
        return 100 * totals(arm, b, key, cells) / totals(arm, b, "groups", cells)

    def values(arm, b, key):
        return [rows[s, arm, b, "id"][key] for s in seeds]

    def paired(b):
        return [sum(hits[s,T,b]) - sum(hits[s,P,b]) for s in seeds]

    def span(vals):
        return f"{min(vals)}–{max(vals)}" if min(vals) != max(vals) else str(min(vals))

    lines = []
    add = lines.append

    def table(header, data):
        add("")
        add("| " + " | ".join(header) + " |")
        add("|---|" + "---:|" * (len(header)-1))
        for row in data:
            add("| " + " | ".join(map(str, row)) + " |")
        add("")

    add("# Pending edits · diagnostics")
    add("")
    n = cfg["locked"]["n"]
    add(f"Each seed faces the same {n} paired layouts per cell. The three shifts contribute "
        f"{3*n:,} pairs. A complete pair has no error at any tick in either history. "
        "The figures below are descriptive, except for the registered 16-update comparison. "
        "Differences are targeted minus predictive in percentage points.")
    add("")
    add("## Does the comparison hold at other budgets?")
    output = []
    for b in budgets:
        d = paired(b)
        results = Counter((x, y) for s in seeds for x, y in zip(hits[s,T,b], hits[s,P,b], strict=True))
        output.append([b, 153+2*b, f"{rate(T,b):.2f}%", f"{rate(P,b):.2f}%",
                       f"{rate(T,b)-rate(P,b):+.2f}",
                       f"{sum(x>0 for x in d)} / {d.count(0)} / {sum(x<0 for x in d)}",
                       results[True,False], results[False,True]])
    table(["Updates", "Labels", "Targeted", "Predictive", "Gap", "Seeds W / T / L",
           "Only targeted", "Only predictive"], output)
    add("The last two columns count seed–layout combinations where just one method solved the pair. "
        "Repeated layouts, budgets and training seeds do not supply extra independent groups.")
    add("")
    add("### Complete pairs gained or lost within each seed")
    table(["Seed", *[f"{b} updates" for b in budgets]],
          [[s, *[f"{paired(b)[i]:+d}" for b in budgets]] for i, s in enumerate(seeds)])
    data = load(run / "contrast.json")["primary"]
    lo, hi = data["crossed95"]
    covered = "includes" if lo <= 0 <= hi else "excludes"
    add(f"At {primary} updates the paired gain ranges from {100*min(data['per_seed']):+.2f} "
        f"to {100*max(data['per_seed']):+.2f} points across seeds. Resampling seeds together "
        f"with layouts gives a sensitivity interval of [{100*lo:+.2f}, {100*hi:+.2f}] points. "
        f"It {covered} zero. Do not generalize the panel mean to all training schedules.")
    add("")
    add("## Complete-pair rates by composition and update budget")
    table(["Arm", "Cell", *map(str,budgets)],
          [[a, c, *[f"{rate(a,b,(c,)):.2f}%" for b in budgets]]
           for a in (T,P) for c in CELLS])
    add("## All methods on the three shifts")
    table(["Arm", *map(str,budgets), "Terminal at 16", "Exact at 16", "Exact at 32"],
          [[a, *[f"{rate(a,b):.2f}%" for b in budgets],
            f"{rate(a,primary,key='successes'):.2f}%",
            *[sum(values(a,b,"equivalent")) for b in (primary,32)]] for a in arms])
    exact = [(s, a, b) for (s,a,b,c), row in rows.items() if c == "id" and row["equivalent"]]
    add("Exact counts refer to full finite-domain output equivalence from reset. "
        "The independent checker exhausts the reachable product or returns a shortest failing word. "
        "Exact tables by seed, arm and budget are " + ", ".join(f"{s} {a} ({b})" for s,a,b in exact) + ".")
    add("")
    better = [str(b) for b in budgets if rate("shortest",b) > rate(T,b)]
    add(f"The shortest-residual ablation outscored targeted at these update counts ({', '.join(better) or 'none'}). "
        "It was outside the validation pool. Neither changing the comparator nor switching "
        "to a different budget after observing these scores would be a fresh test.")
    add("")
    add("## First visible errors at 16 updates")
    table(["Arm", "Wrong bit", "False abstention", "Answered unset", "Before end", "At end"],
          [[a, *[f"{totals(a,primary,'first_'+k):,}" for k in FAULTS[:5]]] for a in arms])
    add(f"Counts cover {2*3*n*len(seeds):,} shifted history evaluations per method across seeds. "
        "Each history with an error contributes once by kind and once by timing. A wrong bit "
        "confuses LEFT and RIGHT. False abstention returns UNKNOWN despite a known value. "
        "Answered unset returns a bit when UNKNOWN was required. The first wrong action need "
        "not locate the earlier faulty transition. Correct histories are omitted.")
    add("")
    add("### Terminal abstention on the missing-information pairs")
    missing = ("unknown",)
    output = []
    for a in arms:
        total = totals(a,primary,"unknown_total",missing)
        correct = totals(a,primary,"unknown_correct",missing)
        abstained = totals(a,primary,"false_abstain",missing)
        output.append([a, f"{correct:,}/{total:,}", f"{abstained:,}/{total:,}",
                       f"{rate(a,primary,missing,'successes'):.2f}%",
                       f"{rate(a,primary,missing):.2f}%"])
    table(["Arm", "Correct UNKNOWN", "False UNKNOWN", "Both final", "Both complete"], output)
    same = all(totals(a,primary,"successes",missing) == totals(a,primary,"complete",missing)
               for a in arms)
    add("Each pair here has one unknown and one answerable member. The two counts refer "
        "to their respective final questions, repeated across seeds. " +
        ("Both scores coincide for every method on this cell. They diverge on the shifts."
         if same else "A pair can have two correct final answers despite earlier errors."))
    add("")
    add("## Query cost at 16 updates")
    table(["Arm", "Labels", "Unique words", "Mean ticks", "Tick range"],
          [[a, span(values(a,primary,"charged_labels")), span(values(a,primary,"unique_words")),
            f"{mean(values(a,primary,'queried_ticks')):.1f}", span(values(a,primary,"queried_ticks"))]
           for a in arms])
    add("Equal label counts allow different word lengths. Ticks include all input events in each "
        "charged query, including repeats. They exclude offline hypothesis search and evaluation. "
        "The [CSV](v2-cells.csv) repeats fit cost and equivalence fields on each cell for a given "
        "seed, method and budget. Count them once per artifact. The word_lengths column lists "
        "length × frequency. Witness entries are event IDs. An empty witness means equivalence.")
    add("")
    add("Rebuild with `python -m tools.v2_diagnostics` from the [sealed receipt](../runs/v2/receipt.json).")
    return "\n".join(lines)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v2")
    parser.add_argument("--out", type=Path, default=ROOT / "docs")
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(args.run.resolve()), "sealed run is read-only")
    rows, hits, cfg = prepare(args.run)
    report = markdown(args.run, rows, hits, cfg)
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "v2-cells.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=next(iter(rows.values())), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows.values())
    (args.out / "v2-diagnostics.md").write_text(report, encoding="utf-8", newline="\n")
    print(f"{len(rows)} cells from {len(hits)} programs in {args.out}")


if __name__ == "__main__":
    main()
