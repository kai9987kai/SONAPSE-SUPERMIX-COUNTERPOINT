"""Export the first winning and losing seed, where present, for each V11 Guarded test."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from counterpoint.io import digest, read, unpack, write
from tools.audit_sentinel import check, SUITES, ARMS, COMMON
from tools.sentinel_case import extract


def describe(run,folder):
    check(not folder.exists() and not folder.resolve().is_relative_to(run.resolve()),
          "use a new directory outside the run")
    registry = read(run/"receipt.json")["sha256"]
    for name in ("start.json","scores.json.gz","ids.bin"):
        check(registry[name]==digest(run/name),"unverified "+name)
    start = read(run/"start.json")
    seeds = start["config"]["seeds"]
    scores = unpack(run/"scores.json.gz")
    ids = np.fromfile(run/"ids.bin",np.uint8).reshape(len(seeds),len(COMMON),4,len(ARMS))
    text = ["# V11 replayable comparisons with Guarded","",
            f"**{start['mode'].capitalize()} study.** The rule for each row is the earliest seed "
            "with a higher or lower total of complete pairs, then the first case on that seed "
            "won by the same method alone. An empty row means no seed had that outcome. "
            "These selected illustrations cannot estimate the frequency of wins or losses.",
            "",
            "The Live link opens the first wrong action. Folder links contain both controllers, "
            "the reference, purchased questions, a two-history trace, a replay file and digests. "
            "The table and trace use one-based ticks. Replay files use zero-based offsets. "
            "Every history must agree with the reference at every tick for its pair to count.",
            "",
            "[Full results](../../../docs/v11/results.md) · [Explorer](../../../demo/sentinel.html) · "
            "[Choose another case](../../../docs/v11-viewer.md) · [Field plans](../../../READ-PLANS.md)"]
    results = []
    for suite,fields in SUITES.items():
        focus = "targeted" if suite in ("long","short") else "standard"
        label = focus.title()
        totals = np.array([sum(r[c]["complete"] for c in fields) for r in scores])
        text.extend(["",f"## {suite.title()} jobs with {label}","",
                     f"| Schedule | Replays | {label} vs Guarded | Seed | Complete pairs | Case | First error | Files |",
                     "|---|---:|---|---:|---:|---|---|---|"])
        for panel in ("pulse","blackout"):
            for b in (1,2):
                programs = ids[:,list(COMMON).index(panel),b-1]
                left = totals[programs[:,ARMS.index(focus)]]
                right = totals[programs[:,ARMS.index("guarded")]]
                for side,sign in (("win",1),("loss",-1)):
                    selected = np.flatnonzero((left-right)*sign>0)
                    if not selected.size:
                        text.append(f"| {panel.title()} | {b} | No seed {side} | — | — | — | — | — |")
                        continue
                    i = int(selected[0])
                    seed = seeds[i]
                    name = f"{suite}-{panel}-{b}-{side}"
                    info = extract(run,folder/name,seed,panel,b,"guarded",suite,outcome=side)
                    a,z = info["programs"][focus],info["programs"]["guarded"]
                    check([a,z]==[int(programs[i,ARMS.index(k)]) for k in (focus,"guarded")],
                          "example assignment mismatch")
                    loser = "guarded" if side=="win" else focus
                    t = info["first_error_tick"][loser]
                    check(t and None in info["first_error_tick"].values(),"wrong orientation")
                    base,frag = info["live"].split("#")
                    href = f"../../../demo/{base}&suite={suite}&archive={suite}-{side}-{a}-{z}#{frag}"
                    text.append(f"| {panel.title()} | {b} | [{side.title()}]({href}) | {seed} | "
                                f"{left[i]:,} vs {right[i]:,} | {info['family'].title()} {info['pair']:,} | "
                                f"{loser.title()} at {t}/{info['ticks']} | [{name}]({name}/) |")
                    results.append(name)
        print("Exported",suite,flush=True)
    check(results,"no examples")
    write(folder/"README.md",("\n".join(text)+"\n").encode("utf-8"))
    return results


def contents(root):
    return {p.relative_to(root).as_posix():digest(p) for p in root.rglob("*") if p.is_file()}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",default=Path("runs/v11"),type=Path)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    if args.verify:
        with TemporaryDirectory() as tmp:
            result = Path(tmp)/"replays"
            examples = describe(args.run,result)
            check(contents(result)==contents(args.out),"missing, extra or changed example files")
        print("Rebuilt",len(examples),"matching bundles")
    else:
        print("Wrote",len(describe(args.run,args.out)),"example bundles")
