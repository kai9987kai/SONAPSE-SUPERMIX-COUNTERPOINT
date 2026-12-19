"""Compare sets of error-free pending-edit histories without any training imports."""
import argparse
from collections import Counter, deque
from hashlib import sha256
import json
from pathlib import Path
from struct import iter_unpack

ROOT = Path(__file__).resolve().parents[1]
PEERS = ("predictive", "shortest", "adaptive", "coverage", "original", "uniform", "plain")


def decode(data):
    """Read archived 18-row CPT1 programs independently of the project codec."""
    if len(data) != 476 or data[:8] != b"CPT1\x12\x0d\x00\x00":
        raise ValueError("expected a pending-edit CPT1 table")
    pairs = list(iter_unpack("<BB", data[8:]))
    if any(s >= 18 or y >= 4 for s, y in pairs) or any(p != (0, 0) for p in pairs[12::13]):
        raise ValueError("invalid CPT1 transition")
    return [pairs[i:i+13] for i in range(0, len(pairs), 13)]


def witnesses(reference, targeted, peer):
    """Shortest lexicographic words exclusive to each program's correct language.

    Every shortest witness has a jointly correct prefix followed by one asymmetric
    error. Once both programs have erred, no continuation can qualify. The first
    visit to a triple suffices because the machines are deterministic.
    """
    initial = (0, 0, 0)
    queue = deque([(initial, [])])
    seen = {initial}
    wins = {"targeted": None, "other": None}
    while queue:
        (r, t, p), prefix = queue.popleft()
        for event in range(13):
            nr, expected = reference[r][event]
            nt, y = targeted[t][event]
            np, z = peer[p][event]
            if y == expected == z:
                successor = (nr, nt, np)
                if successor not in seen:
                    seen.add(successor)
                    queue.append((successor, prefix + [event]))
            elif (y == expected) != (z == expected):
                direction = "targeted" if y == expected else "other"
                if wins[direction] is None:
                    wins[direction] = prefix + [event]
                    if all(wins.values()):
                        return wins
    return wins


def compare(run):
    receipt = json.loads((run / "receipt.json").read_bytes())
    observed = {p.relative_to(run).as_posix(): sha256(p.read_bytes()).hexdigest()
                for p in run.rglob("*") if p.is_file()
                and p.name != "receipt.json" and not p.name.endswith(".tmp")}
    if observed != receipt["sha256"]:
        raise ValueError("v2 receipt mismatch")
    start = json.loads((run / "start.json").read_bytes())
    cfg = start["config"]
    seeds, budgets = cfg["seeds"], cfg["budgets"]
    if (start["mode"] != "locked" or cfg["version"] != 2 or
            len(set(seeds)) != len(seeds) or len(seeds) != 10 or budgets != [4, 8, 16, 32]
            or any(type(s) is not int for s in seeds)):
        raise ValueError("expected a complete pending-edit campaign")
    reference = decode((run / "reference.cpt").read_bytes())
    rows = []
    for seed in seeds:
        for budget in budgets:
            folder = run / str(seed) / str(budget)
            targeted = decode((folder / "targeted.cpt").read_bytes())
            for name in PEERS:
                peer = decode((folder / (name + ".cpt")).read_bytes())
                result = witnesses(reference, targeted, peer)
                rows.append(dict(seed=seed, budget=budget, peer=name, **result))
    return rows


def relation(row):
    if row["targeted"] is not None:
        return "incomparable" if row["other"] is not None else "targeted_superset"
    return "peer_superset" if row["other"] is not None else "equal"


def write_report(run, out):
    if out.resolve().is_relative_to(run.resolve()) or out.suffix != ".json":
        raise ValueError("choose a JSON output outside the sealed run")
    rows = compare(run)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8", newline="\n")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v2")
    parser.add_argument("--out", type=Path, default=ROOT / "build/dominance.json")
    args = parser.parse_args()
    rows = write_report(args.run, args.out)
    print(json.dumps({"comparisons": len(rows), "relations": Counter(map(relation, rows))}))
