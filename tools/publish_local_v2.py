"""Build the offline lab and score explorer from a sealed, locked v2 campaign."""
import argparse
import json
from pathlib import Path
from challenge import domain, learn
from counterpoint.io import read, unpack, index, digest, write


def js(key, obj):
    raw = json.dumps(obj, separators=(",", ":"), allow_nan=False)
    return f"globalThis.{key}={raw};\n".encode()


def bundle(root, demo):
    if demo.resolve().is_relative_to(root.resolve()):
        raise ValueError("demo output must be outside the sealed campaign")
    seal = read(root / "receipt.json")
    if seal["sha256"] != index(root, ("receipt.json",)):
        raise ValueError("campaign receipt mismatch")
    start = read(root / "start.json")
    cfg = start["config"]
    if start["mode"] != "locked" or cfg["version"] != 2:
        raise ValueError("a locked v2 campaign is required")
    models = {s:{b:{m:list((root / str(s) / str(b) / f"{m}.cpt").read_bytes())
                    for m in learn.ARMS} for b in cfg["budgets"]} for s in cfg["seeds"]}
    data = {k:cfg[k] for k in ("seeds","budgets","primary")}
    data.update(events=domain.EVENTS, actions=domain.ACTIONS, models=models,
                reference=list((root / "reference.cpt").read_bytes()), receipt=digest(root / "receipt.json"))
    # Store the layouts once. The viewer re-executes selected controllers to
    # locate disagreements, then checks counts against the sealed summary.
    groups = unpack(root / "locked.json.gz")
    words = [[g["cell"], g["index"], *(bytes(w).hex() for w in g["words"])] for g in groups]
    report = {"words": words, "selection":read(root / "selection.json")["winner"],
              "contrast":read(root / "contrast.json"), "scores":read(root / "scores.json"),
              "receipt":data["receipt"], "gate":cfg["gate"]}
    live_bytes, report_bytes = js("CP_LIVE", data), js("CP_REPORT", report)
    write(demo / "live-data.js", live_bytes)
    write(demo / "challenge-data.js", report_bytes)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, default=Path("runs/v2"))
    p.add_argument("--demo", type=Path, default=Path("demo"))
    args = p.parse_args()
    bundle(args.run, args.demo)
