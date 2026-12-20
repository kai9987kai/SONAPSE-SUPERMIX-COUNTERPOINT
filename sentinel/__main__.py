"""Local registered replay experiment."""
import argparse
import os
from pathlib import Path

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

from .campaign import execute, freeze


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("develop","run"):
        commands.add_parser(name).add_argument("--out", type=Path, required=True)
    commands.add_parser("verify").add_argument("--run", type=Path, required=True)
    commands.add_parser("freeze").add_argument("--dev", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        freeze(args.dev)
    elif args.command == "verify":
        execute(args.run, verify=True)
    else:
        execute(args.out, development=args.command == "develop")


if __name__ == "__main__":
    main()
