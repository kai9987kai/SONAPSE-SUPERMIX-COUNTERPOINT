"""Post-run sensitivity to the random mount on reliable public drawings.

Use every possible device under each registered public order and menu. No
purchases, new task inputs or changes to the registered estimates or gates.
Scores are lookups of programs already present in the sealed table registry.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
from io import StringIO
from pathlib import Path

from counterpoint.io import digest, read, unpack, write
from tools.audit_balance import PRIMARY, STRUCTURED, flags, layout, possibilities, schedule
from tools.audit_delta import PRIMARY as PRIOR
from tools.explain_balance import Plans


def values(records):
    n = sum(records[k] for k in ("wins","ties","losses"))
    return dict(branches=n,gain=records["gap"]/n,wins=records["wins"],ties=records["ties"],
                losses=records["losses"],exact_repairs=records["repairs"],
                forecast_positive=records["positive"],forecast_negative=records["negative"],
                opposite_sign=records["opposite"],net_practice_change=records["forecast"]/n)


def add(row,d,practice,repair):
    row["wins" if d>0 else "losses" if d<0 else "ties"] += 1
    row["gap"] += d
    row["repairs"] += repair
    row["forecast"] += practice
    row["positive"] += practice>0
    row["negative"] += practice<0
    row["opposite"] += d*practice<0


def summarize(run,out):
    if out.resolve().is_relative_to(run.resolve()):
        raise ValueError("report must stay outside the campaign")
    receipt = read(run/"receipt.json")["sha256"]
    for key in ("start.json","ids.json","tables.bin","scores.json.gz","practice.json","products.json"):
        if digest(run/key)!=receipt[key]:
            raise ValueError("changed evidence")
    header = read(run/"start.json")
    if header["mode"]!="locked" or header["config"]["version"]!=10:
        raise ValueError("requires the V10 archive")
    cfg = header["config"]
    seeds = cfg["seeds"]
    ids = read(run/"ids.json")
    plans = Plans()
    p = plans.predictor
    if p.receipt!=read(run/"practice.json"):
        raise ValueError("practice mismatch")
    bits = tuple(flags(p.top))
    keys = [p.keys[t] for t in bits]
    tables = (run/"tables.bin").read_bytes()
    lookup = {tables[i:i+476]:i//476 for i in range(0,len(tables),476)}
    # Compile in the hypothetical true device's coordinates. Require every
    # requested table to match a previously scored program, byte for byte.
    programs = {(t,d):lookup[p.table(bit.bit_length()-1,key)]
                for t,key in enumerate(keys) for d,bit in enumerate(bits)}
    if len(programs)!=576 or len(lookup)!=24:
        raise ValueError("incomplete controller registry")
    exact = [not v["witness"] for v in read(run/"products.json")]
    scores = unpack(run/"scores.json.gz")
    denom = cfg["locked"]["n"]*4
    totals = {name:[sum(row[c]["complete"] for c in cells) for row in scores]
              for name,cells in (("two-jobs",PRIMARY),("replication",PRIOR))}
    rows = []
    def store(name,panel,budget,order,truth,sampled,counts):
        summary = values(counts)
        summary["gain"] /= denom
        summary["net_practice_change"] /= p.receipt["pairs"]
        rows.append(dict(suite=name,panel=panel,budget=budget,order=order,truth=truth,
                         sampled_seeds=sampled,**summary))

    def ports(key):
        return " ".join(map(str,key))

    for panel in STRUCTURED:
        if panel=="stress":
            continue
        groups = defaultdict(Counter)
        sample = Counter()
        for seed in seeds:
            order = tuple(layout(seed,panel))
            # Compute the public plan first. Use the private assignment only
            # to confirm the link between this diagnostic and the paid run.
            _,branches = plans.plan(seed,panel)
            if {keys[v[0]] for v in branches}!=set(possibilities(panel,order)):
                raise ValueError("unsupported plan")
            actual = schedule(seed,panel)[0]
            sample[order,actual] += 1
            for t,x,a,y,b,first,second in branches:
                truth = keys[t]
                for budget,l,r,forecast in ((1,x,a,sum(first)),(2,y,b,sum(second))):
                    local,targeted = programs[t,l],programs[t,r]
                    if actual==truth:
                        recorded = ids[panel][str(seed)][str(budget)]
                        if (recorded["local"],recorded["targeted"])!=(local,targeted):
                            raise ValueError("scheduled and hypothetical deployments disagree")
                    if exact[local] and not exact[targeted]:
                        raise ValueError("lost a correct Local program")
                    if budget==1 and exact[targeted]!=exact[local]:
                        raise ValueError("one-replay ceiling violated")
                    if budget==2 and local!=targeted and forecast<=256:
                        raise ValueError("second-replay threshold violated")
                    repair = int(exact[targeted] and not exact[local])
                    for name,counts in totals.items():
                        d = counts[targeted]-counts[local]
                        add(groups[name,budget,order,truth],d,forecast,repair)
        if len(groups)!=4*96 or sum(sample.values())!=len(seeds):
            raise ValueError("incomplete coverage")
        for name in totals:
            for b in (1,2):
                branches = Counter()
                for (suite,budget,order,t),row in sorted(groups.items()):
                    if (suite,budget)!=(name,b):
                        continue
                    store(name,panel,b,ports(order),ports(t[i] for i in (4,5,6,8)),
                          sample[order,t],row)
                    # Counter addition discards negative net changes.
                    branches.update(row)
                store(name,panel,b,"all","all",len(seeds),branches)
                if rows[-1]["branches"]!=4*len(seeds):
                    raise ValueError("missing mounting")
        print(panel,"all four mounts per public menu verified",flush=True)
    raw = StringIO()
    writer = csv.DictWriter(raw,fieldnames=rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    write(out,raw.getvalue().encode("utf-8"))


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--run",type=Path,default=Path("runs/v10"))
    cli.add_argument("--out",type=Path,default=Path("build/v10-mounts.csv"))
    args = cli.parse_args()
    summarize(args.run,args.out)
