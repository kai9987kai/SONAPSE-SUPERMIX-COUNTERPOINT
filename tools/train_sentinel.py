"""Prepare or independently repeat the offline V11 public survey and optimization."""
import argparse
from pathlib import Path
from challenge.domain import trace
from counterpoint.io import packed, unpack, save, read, write
from sentinel import survey
from sentinel.replay import POLICY


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare",type=Path,help="write an intermediate survey")
    parser.add_argument("--survey",type=Path,help="reuse a saved survey for development")
    parser.add_argument("--output",type=Path,default=POLICY)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    if args.verify and (args.survey or args.prepare):
        parser.error("verification requires the full survey")
    if args.survey:
        data = unpack(args.survey)
    else:
        data = survey.collect(lambda word:trace(word)[-1])
    if args.prepare:
        write(args.prepare,packed(data))
        return
    from sentinel.optimize import train
    policy = train(data)
    if args.verify:
        if policy!=read(args.output):
            raise ValueError("trained policy differs")
        print("Verified public survey and optimization")
    elif args.output.exists() and read(args.output)!=policy:
        raise ValueError("refusing to overwrite a different policy")
    else:
        save(args.output,policy)


if __name__=="__main__":
    main()
