"""COUNTERPOINT 2. Use a dedicated output folder per run."""
import argparse
import os
from pathlib import Path

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

from .campaign import CONFIG, execute, freeze, read, check_seal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("develop", "run"):
        commands.add_parser(name).add_argument("--out", required=True, type=Path)
    commands.add_parser("freeze").add_argument("--dev", required=True, type=Path)
    commands.add_parser("verify").add_argument("--run", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "freeze":
        freeze(args.dev)
    elif args.command == "verify":
        check_seal(args.run)
        execute(args.run, read(CONFIG), read(args.run / "start.json")["mode"], verify=True)
    else:
        execute(args.out, read(CONFIG), "locked" if args.command == "run" else "development")


if __name__ == "__main__":
    main()
