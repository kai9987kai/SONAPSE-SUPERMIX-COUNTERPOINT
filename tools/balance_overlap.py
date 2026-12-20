"""Post-run diagnostics for paired wins and acquisition length on the same seeds.

The unit is always one registered seed. The two suites score different words
on the same programs. Length is an outcome of the policy, so the strata are
descriptive and should never be used to select devices or calculate a pass.
"""
from argparse import ArgumentParser
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path

from counterpoint.io import save


def sign(x):
    return "W" if x > 0 else "L" if x < 0 else "T"


def paths(columns):
    return dict(sorted(Counter("".join(map(sign, row)) for row in zip(*columns, strict=True)).items()))


def compare(row, costs):
    """Check the archived per-seed differences, then split by input length."""
    diff = row["per_seed"]
    groups = {k: [] for k in ("shorter", "equal", "longer")}
    for value, (a, b) in zip(diff, costs, strict=True):
        groups["shorter" if a < b else "longer" if a > b else "equal"].append(value)
    cnt = Counter(map(sign, diff))
    if ([cnt[k] for k in "WTL"] != [row[k] for k in ("wins", "ties", "losses")] or
            sum(diff)/len(diff) != row["gain"]):
        raise ValueError("per-seed results disagree with registered contrast")
    return {k: dict(seeds=len(g), gain=sum(g)/len(g) if g else None,
                    wins=sum(x > 0 for x in g), ties=g.count(0), losses=sum(x < 0 for x in g))
            for k,g in groups.items()}


def report(run):
    receipt = (run/"receipt.json").read_bytes()
    hashes = json.loads(receipt)["sha256"]

    def load(name):
        raw = (run/name).read_bytes()
        if sha256(raw).hexdigest() != hashes[name]:
            raise ValueError(f"changed archive input {name}")
        return json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)

    start = load("start.json")
    cfg = start["config"]
    if (start["mode"] != "locked" or cfg["version"] != 10 or
            cfg["focal"] != [1, 2] or cfg["seeds"] != list(range(90001, 94097))):
        raise ValueError("expected the V10 evaluation")
    panels = cfg["panels"]
    costs = {p: {"1": [], "2": []} for p in panels}
    for seed in cfg["seeds"]:
        log = load(f"{seed}/costs.json.gz")
        for p, budgets in costs.items():
            for b, values in budgets.items():
                entries = [log[p][b][a] for a in ("targeted", "local")]
                if any(r["labels"] != panels[p]["common"]+2*int(b) for r in entries):
                    raise ValueError("wrong answer budget")
                values.append(tuple(r["ticks"] for r in entries))

    result = dict(receipt_sha256=sha256(receipt).hexdigest(), seeds=len(cfg["seeds"]),
                  key=dict(W="win", T="tie", L="loss"), suites={})
    by_panel = {p: [] for p in panels}
    for suite, prefix in (("two-jobs", ""), ("replication", "replication-")):
        rows = load(prefix+"contrast.json")
        stage = result["suites"][suite] = {}
        for p in panels:
            pair = [rows[p][b]["local"] for b in ("1","2")]
            length = {b: compare(row, costs[p][b]) for b, row in zip(("1","2"), pair)}
            gaps = [row["per_seed"] for row in pair]
            stage[p] = dict(one_then_two=paths(gaps), by_input_length=length)
            by_panel[p].extend(gaps)
    result["both_suites_order"] = ["two-jobs 1","two-jobs 2","replication 1","replication 2"]
    result["both_suites"] = {p: paths(gaps) for p, gaps in by_panel.items()}
    result["all_eight_order"] = [p+" "+k for p in ("pulse","blackout") for k in result["both_suites_order"]]
    result["all_eight"] = paths(by_panel["pulse"]+by_panel["blackout"])
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=Path("runs/v10"))
    parser.add_argument("--out", type=Path, default=Path("build/v10-overlap.json"))
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(args.run.resolve()) or args.out.suffix != ".json":
        parser.error("choose a JSON file outside the campaign")
    save(args.out, report(args.run))
