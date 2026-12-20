"""Print the eight registered Local checks or all panels from a sealed V10 run."""
import argparse
from hashlib import sha256
import json
from pathlib import Path


def summarize(run,all_panels=False):
    hashes = json.loads((run/"receipt.json").read_bytes())["sha256"]

    def load(name):
        raw = (run/name).read_bytes()
        if sha256(raw).hexdigest()!=hashes[name]:
            raise ValueError(f"modified input {name}")
        return json.loads(raw)

    start = load("start.json")
    if start["mode"]!="locked" or start["config"]["version"]!=10:
        raise ValueError("expected V10 locked results")
    primary = ("pulse","blackout")
    required,strict,promotion = [],[],[]
    lines = []
    for title,prefix,cells in (("Two jobs","",("parcel","switch","overwrite","blank")),
                                ("V9 replication","replication-",("curtain","hinge","fuse","phantom"))):
        results = load(prefix+"contrast.json")
        decisions = load(prefix+"decision.json")
        lines.extend(["",f"## {title}","",
                      "| Condition | Replays | Targeted | Local | Gain | Crossed 95% | Weakest family | W / T / L | Win share | Loss upper | vs Guarded | Consistent |",
                      "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"])
        for name in results if all_panels else primary:
            if name in primary:
                strict.append(decisions[name]["strict"])
                promotion.append(decisions[name]["promotion"])
            for b in ("1","2"):
                row = results[name][b]["local"]
                rule = decisions[name]["gates"][b]["local"]
                previous = results[name][b]["guarded"]["gain"]
                if name in primary:
                    required.append(rule["consistent"])
                low,high = row["crossed95"]
                weak = min(row["by_cell"][key] for key in cells)
                fraction = rule["win_share"]
                share = f"{fraction:.2%}" if fraction is not None else "All tied"
                passed = "Pass" if rule["consistent"] else "Miss"
                lines.append(f"| {name.title()} | {b} | {row['targeted']:.3%} | {row['baseline']:.3%} | "
                             f"{100*row['gain']:+.3f} | {100*low:+.3f} to {100*high:+.3f} | "
                             f"{100*weak:+.3f} | {row['wins']} / {row['ties']} / {row['losses']} | "
                             f"{share} | {rule['loss_upper95']:.2%} | {100*previous:+.3f} | {passed} |")
    if len(required)!=8:
        raise ValueError("missing required comparison")
    result = "passed" if all(required) else "missed"
    verdict = lambda values:"passed" if all(values) else "missed"
    return "\n".join(["# Targeted versus Local","",
                      f"Replicated consistency **{result}** with {sum(required)} of 8 required checks. "
                      f"The all-seed strict test {verdict(strict)} and promotion {verdict(promotion)} across the required panels.",
                      "", "Each row uses 4,096 paired seeds. Gains and interval endpoints are percentage points. "
                      "Win share excludes ties. The upper 95% loss bound counts all seeds. W, T and L count wins, ties and losses. "
                      "The last gain compares against V9 Targeted on the same histories. Only Pulse and Blackout enter replicated consistency.",
                      *lines,""])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,default=Path("runs/v10"))
    p.add_argument("--all",action="store_true")
    p.add_argument("--out",type=Path)
    args = p.parse_args()
    text = summarize(args.run,args.all)
    if args.out:
        if args.out.resolve().is_relative_to(args.run.resolve()):
            p.error("report must stay outside the run")
        args.out.parent.mkdir(exist_ok=True,parents=True)
        args.out.write_text(text,encoding="utf-8",newline="\n")
    else:
        print(text,end="")
