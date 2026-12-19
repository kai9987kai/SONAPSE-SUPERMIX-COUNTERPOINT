"""Build the offline results view solely from already sealed campaign records."""

import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CELLS = ("id", "interleave", "reset")


def collect(folder):
    receipt = (folder / "receipt.json").read_bytes()
    hashes = json.loads(receipt)["sha256"]

    def load(name):
        raw = (folder / name).read_bytes()
        if sha256(raw).hexdigest() != hashes[name]:
            raise ValueError(f"receipt mismatch for {name}")
        return json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)

    config = load("start.json")["identity"]["config"]
    if config["mode"] != "locked":
        raise ValueError("a sealed locked campaign is required")
    contrast = load("contrast.json")
    baseline = load("selection.json")["choice"]["comparator"]
    if not baseline or contrast.get("comparator") != baseline:
        raise ValueError("no confirmed matched comparator")
    groups = load("locked.json.gz")
    seeds = config["seeds"]
    methods = ["targeted", *config["compare"]]
    methods += [f"{m}_{n}" for m in methods for n in (4, 6)]
    controls = ["rule", "synthesis", "reference", "all_edges", "reactive",
                "window4", "ngram", "shuffled", "gru", "int8", "teacher_targeted", "teacher_predictive"]
    summaries = {m: [] for m in methods + controls}
    failures, blind = {}, []
    for seed in seeds:
        summary = load(f"score-{seed}.json")
        records = load(f"cases-{seed}.json.gz")["canonical"]
        raw = summary["cells"]["blind1"]["targeted"]
        blind.append([[raw[c]["successes"], raw[c]["groups"]] for c in CELLS])
        for method, rows in summaries.items():
            counts = summary["cells"]["canonical"][method]
            rows.append([summary["bytes"][method], *[
                [counts[c]["successes"], counts[c]["groups"]] for c in (*CELLS, "unknown")]])
            if method in failures:
                continue
            for group, case, ref in zip(groups, records[method], records["reference"], strict=True):
                if group[0] not in CELLS[1:] or all(p[0] == y[0] for p, y in zip(case, ref)):
                    continue
                # Store only recorded facts. No model execution or new labels.
                failures[method] = {"seed": seed, "cell": group[0], "index": group[1],
                                    "words": [list(bytes.fromhex(w)) for w in group[2]],
                                    "actual": case, "expected": [y[0] for y in ref]}
                break
    return {"receipt": sha256(receipt).hexdigest(), "seeds": seeds, "contrast": contrast,
            "methods": config["compare"], "controls": controls, "scores": summaries,
            "failures": failures, "blind": blind, "decoders": load("audit.json")["decoding"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v1")
    parser.add_argument("--out", type=Path, default=ROOT / "demo/results-data.js")
    args = parser.parse_args()
    data = json.dumps(collect(args.run), separators=(",", ":"), allow_nan=False)
    args.out.write_text("globalThis.CPT_RESULTS = " + data + ";\n", encoding="utf-8", newline="\n")
    print(args.out)
