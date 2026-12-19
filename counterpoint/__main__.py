"""Run python -m counterpoint --help from the project root."""
import argparse
import os
from pathlib import Path
import sys
from time import perf_counter

from .io import ROOT, read, save, sources, utc

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"


def main():
    start = perf_counter()
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="action", required=True)
    for action in ("smoke", "run", "freeze", "verify"):
        child = cmd.add_parser(action)
        if action == "verify":
            child.add_argument("--run", type=Path, required=True)
        elif action != "freeze":
            child.add_argument("--out", type=Path, required=action == "run", default=ROOT / "build/smoke")
            if action == "run":
                child.add_argument("--config", type=Path, required=True)
                child.add_argument("--development", action="store_true")
    args = parser.parse_args()
    config = ROOT / "configs/protocol-v1.json"
    if args.action == "freeze":
        lock = ROOT / "configs/freeze-v1.json"
        if lock.exists():
            if sources() != read(lock)["files"]:
                raise SystemExit("Already frozen. Use a fresh registration for changed sources.")
        else:
            save(lock, {"utc": utc(), "files": sources()})
        print(lock)
        return
    from . import campaign
    if args.action == "verify":
        campaign.verify(args.run)
    else:
        cfg = read(config)
        if args.action == "smoke":
            cfg.update(mode="smoke", seeds=cfg["seeds"][:1], gru_steps=12)
        elif read(args.config) != cfg:
            raise SystemExit("Only protocol-v1 is registered. Use --development for a non-locked run.")
        elif args.development:
            cfg.update(mode="development", seeds=cfg["seeds"][:1])
        campaign.run(cfg, args.out.resolve(), start, sys.argv[1:])


if __name__ == "__main__":
    main()
