"""Descriptive V10 Targeted vs Local breakdown, independent of promotion gates.

Run with python -B -m tools.balance_behavior --run runs/v10 --out runs/v10-behavior.json.
Programs are unchanged when their archived IDs match. For distinct IDs, exactness
comes from the product witness. Wins, ties and losses compare primary clean-pair
totals per seed. Gained and lost pairs count individual matched changes, even
within tied seeds. All fractions use all seeds, including repeated programs.
"""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from counterpoint.io import save
from balance.cohort import CELLS, PRIMARY, REPLICATION

PATTERNS = ("flip_only", "swap_only", "swap_swap_flip_flip", "flip_swap")
CATEGORIES = ("unchanged", "exact_repairs", "exact_regressions", "both_inexact", "both_exact")


class _HashReader:
    """Check the archived compressed bytes as gzip consumes the stream."""
    def __init__(self, source):
        self.source = source
        self.digest = sha256()

    def read(self, size=-1):
        block = self.source.read(size)
        self.digest.update(block)
        return block


def _profiles(stream, scores, exact, n):
    """Read one table at a time. Retain one bit per primary pair for matched changes."""
    profiles = {PRIMARY:([],[]), REPLICATION:([],[])}
    size = len(CELLS) * n * 4
    for table, cells in enumerate(scores):
        block = stream.read(size)
        if len(block) != size:
            raise ValueError("truncated cases")
        rows = np.frombuffer(block, np.uint8).reshape(len(CELLS), n, 2, 2)
        first = rows[..., 1]
        clean = (first == 255).all(axis=2)
        totals = clean.sum(axis=1)
        if (set(cells) != set(CELLS) or any(cells[c]["groups"] != n for c in CELLS)
                or totals.tolist() != [cells[c]["complete"] for c in CELLS]
                or (exact[table] and not clean.all())
                or np.any((first[:-4]>126) & (first[:-4]!=255))):
            raise ValueError(f"case and score mismatch for table {table}")
        for families,(counts,masks) in profiles.items():
            primary = clean[[CELLS.index(c) for c in families]]
            # Cancellation, pattern and delay refer to the contrasting job.
            strata = primary.reshape(4,-1,2,4,4).sum(axis=(0,1,4))
            counts.append(np.r_[totals,strata.ravel(),primary.sum()])
            masks.append(int.from_bytes(np.packbits(primary).tobytes(),"big"))
    if stream.read(1):
        raise ValueError("trailing cases")
    return {k:(np.array(c,dtype=np.int64),m) for k,(c,m) in profiles.items()}


def _compare(ids, budget, exact, counts, masks, n):
    pairs = Counter((s[budget]["targeted"], s[budget]["local"]) for s in ids.values())
    programs = {name: dict(seeds=0, wins=0, ties=0, losses=0,
                           gained_pairs=0, lost_pairs=0, net_pairs=0)
                for name in CATEGORIES}
    target = np.zeros(counts.shape[1], dtype=np.int64)
    local = np.zeros_like(target)
    for (t, l), weight in pairs.items():
        if any(type(i) is not int or not 0 <= i < len(exact) for i in (t, l)):
            raise ValueError("invalid table ID")
        target += counts[t] * weight
        local += counts[l] * weight
        if t == l:
            category = "unchanged"
        elif exact[t] != exact[l]:
            category = "exact_repairs" if exact[t] else "exact_regressions"
        else:
            category = "both_exact" if exact[t] else "both_inexact"
        group = programs[category]
        diff = int(counts[t, -1] - counts[l, -1])
        group["seeds"] += weight
        group["wins" if diff > 0 else "losses" if diff < 0 else "ties"] += weight
        group["gained_pairs"] += (masks[t] & ~masks[l]).bit_count() * weight
        group["lost_pairs"] += (masks[l] & ~masks[t]).bit_count() * weight
        group["net_pairs"] += diff * weight

    def rates(index, per_seed):
        a, b = int(target[index]), int(local[index])
        total = len(ids) * per_seed
        return dict(pairs=total, targeted=a/total, local=b/total, gain=(a-b)/total)

    primary = rates(-1, len(PRIMARY)*n)
    primary.update({k: sum(g[k] for g in programs.values()) for k in programs["unchanged"]})
    by_family = {c: rates(i, n) for i, c in enumerate(CELLS)}
    by_pattern = {p: {label: rates(len(CELLS) + 4*j + i, len(PRIMARY)*n//8)
                      for j, label in enumerate(("no_cancel", "cancel"))}
                  for i, p in enumerate(PATTERNS)}
    return dict(primary=primary, programs=programs, by_family=by_family, by_pattern=by_pattern)


def summarize(run):
    """Verify the five consumed inputs against the receipt. Never open held-out words."""
    receipt = (run/"receipt.json").read_bytes()
    hashes = json.loads(receipt)["sha256"]

    def load(name):
        raw = (run/name).read_bytes()
        if sha256(raw).hexdigest() != hashes.get(name):
            raise ValueError(f"changed archive input {name}")
        return json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)

    header = load("start.json")
    cfg = header["config"]
    if header["mode"] != "locked" or cfg["version"] != 10 or cfg["focal"] != [1, 2]:
        raise ValueError("expected a locked V10 run")
    n = cfg["locked"]["n"]
    seeds = set(map(str, cfg["seeds"]))
    ids, products, scores = load("ids.json"), load("products.json"), load("scores.json.gz")
    if (not seeds or len(seeds) != len(cfg["seeds"]) or not ids or set(ids) != set(cfg["panels"])
            or any(set(panel) != seeds for panel in ids.values()) or n < 32 or n % 32
            or not scores or len(products) != len(scores)):
        raise ValueError("invalid V10 dimensions")
    exact = [p["witness"] == [] for p in products]
    with (run/"cases.gz").open("rb") as source:
        reader = _HashReader(source)
        with gzip.GzipFile(fileobj=reader, mode="rb") as stream:
            profiles = _profiles(stream, scores, exact, n)
        if reader.digest.hexdigest() != hashes.get("cases.gz"):
            raise ValueError("changed archive input cases.gz")
    def summarize_suite(families):
        counts,masks = profiles[families]
        return {p:{b:_compare(panel,b,exact,counts,masks,n) for b in ("1","2","4","8")}
                for p,panel in ids.items()}
    return dict(receipt_sha256=sha256(receipt).hexdigest(),metric="complete",
                primary_families=PRIMARY,replication_families=REPLICATION,
                pairs_per_family=n,seeds=len(seeds),panels=summarize_suite(PRIMARY),
                replication=summarize_suite(REPLICATION))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(args.run.resolve()):
        parser.error("output must stay outside the archive")
    save(args.out, summarize(args.run))


if __name__ == "__main__":
    main()
