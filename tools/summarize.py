"""Flatten every sealed cell and replica without pooling renderings or seeds."""
import argparse
from csv import DictWriter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]


def summarize(run, out):
    receipt = json.loads((run / "receipt.json").read_bytes())

    def read(name):
        data = (run / name).read_bytes()
        if sha256(data).hexdigest() != receipt["sha256"][name]:
            raise ValueError("invalid digest " + name)
        return json.loads(data)

    cfg = read("start.json")["identity"]["config"]
    out.mkdir(parents=True, exist_ok=True)
    rows, aggregates = [], {}
    for seed in cfg["seeds"]:
        summary = read(f"score-{seed}.json")
        for view, key in summary["aliases"].items():
            for method, cells in summary["cells"][key].items():
                size = summary["bytes"][method]
                for cell, counts in cells.items():
                    rows.append(dict(seed=seed, view=view, decoded_stream=key, method=method,
                                     bytes=size, cell=cell, **counts))
                if view == "canonical":
                    a, b = cells["interleave"], cells["reset"]
                    ood = (a["successes"] + b["successes"]) / (a["groups"] + b["groups"])
                    teacher = (a["teacher_agree"] + b["teacher_agree"]) / (a["trials"] + b["trials"])
                    metrics = [ood, teacher] + [cells[c]["successes"] / cells[c]["groups"]
                                              for c in ("id", "interleave", "reset", "unknown")]
                    aggregates.setdefault(method, []).append((size, metrics))
    with (out / "cells.csv").open("w", newline="", encoding="utf-8") as f:
        writer = DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    lines = [
        "# All methods and seeds",
        "",
        "Percentages are means across the five seeds, using canonical tokens. Each of familiar, interleaved and reset contains 288 pairs. OOD combines the latter two. A success requires both answers. Unknown uses 288 separate single questions. GRU agreement compares individual terminal predictions on the 1,152 answerable OOD histories per seed. Agreement can include shared errors.",
        "",
        "| Program | Bytes | OOD | GRU agreement | Familiar | Interleaved | Reset | Unknown |",
        "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for method, items in sorted(aggregates.items()):
        sizes = sorted(set(s or 0 for s, _ in items))
        cols = [method, "–".join(str(n or "—") for n in sizes)]
        cols.extend(f"{100 * mean(values):.2f}%" for values in zip(*(x for _, x in items)))
        lines.append("| " + " | ".join(cols) + " |")
    lines += ["", "## Correct OOD pairs out of 576", "",
              "| Program | " + " | ".join(map(str, cfg["seeds"])) + " |",
              "|---|" + "---:|" * len(cfg["seeds"])]
    for method, items in sorted(aggregates.items()):
        totals = [str(round(m[0] * 576)) for _, m in items]
        lines.append("| " + method + " | " + " | ".join(totals) + " |")
    lines += ["", "The teacher_ prefix denotes a table fitted from frozen GRU answers. Unprefixed replay tables use oracle labels. The suffixes _4 and _6 denote merged row counts. Dashes indicate code-only controls. Sizes are serialized bytes only. See [all denominators](cells.csv) for every view, decoder alias, seed, full trace and abstention count."]
    (out / "scores.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)} rows from {len(aggregates)} methods")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, default=ROOT / "runs/v1")
    p.add_argument("--out", type=Path, default=ROOT / "docs")
    args = p.parse_args()
    summarize(args.run, args.out)
