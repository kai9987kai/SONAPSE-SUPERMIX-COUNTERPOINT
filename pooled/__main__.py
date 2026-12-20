"""Run or reconstruct the independent paired follow-up."""
from argparse import ArgumentParser
import os
from pathlib import Path

for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[name] = "1"


def main():
    from . import campaign
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("develop","freeze","run","verify"))
    parser.add_argument("--out",type=Path)
    parser.add_argument("--workers",type=int,choices=(1,2,3,4),default=2)
    args = parser.parse_args()
    if args.action=="freeze":
        if args.out:
            parser.error("freeze reads runs/pooled-dev only")
        campaign.freeze()
    else:
        if not args.out:
            parser.error("specify --out")
        campaign.run(args.out.resolve(),args.action=="develop",args.workers,args.action=="verify")


if __name__=="__main__":
    main()
