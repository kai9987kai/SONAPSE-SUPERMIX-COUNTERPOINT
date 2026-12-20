"""Generate the V11 comparison, cost, joint-seed and family tables from a sealed run."""
import argparse
import csv
from io import StringIO
from pathlib import Path

import numpy as np

from counterpoint.io import write
from tools.audit_sentinel import (registration, read, digest, check, SUITES, CELLS,
                                  COMMON, ARMS, BUDGETS, save_audit)

PRIMARY = ("pulse","blackout")
WORKLOADS = (("inspected", ("long","short")), ("original", ("double","single")))


def csv_bytes(rows):
    text = StringIO()
    writer = csv.DictWriter(text,fieldnames=tuple(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode("utf8")


def costs(run, cfg, shape):
    """Keep per-seed differences for an equal-input-length diagnostic."""
    counts = np.empty(shape+(3,),np.uint16)
    for i,seed in enumerate(cfg["seeds"]):
        info = read(run/f"seeds/{seed}.json.gz")
        check(info["seed"]==seed,"checkpoint order")
        for j,p in enumerate(COMMON):
            for k,b in enumerate(BUDGETS):
                vals = info["costs"][p][str(b)]
                for l,a in enumerate(ARMS):
                    x = vals[a]
                    counts[i,j,k,l] = (x["labels"],x["unique"],x["ticks"])
        if not (i+1)%2048:
            print("Cost rows",i+1,flush=True)
    check((counts[...,0]==counts[:1,:,:,:1,0]).all(),"label mismatch across buyers")
    check((counts[...,0]>=counts[...,1]).all(),"unique labels")
    return counts


def absolute(scores,ids,counts):
    """Weight the common 24-controller score table by each policy's assignments."""
    curves, families = [], []
    fields = ("groups","complete","successes","correct","tick_correct","ticks")
    matrices = {k:np.array([[model[c][k] for c in CELLS] for model in scores],np.int64)
                for k in fields}
    complete = {}
    for suite, cells in SUITES.items():
        complete[suite] = matrices["complete"][:,[CELLS.index(c) for c in cells]].sum(1)
    n = len(ids)
    for j,p in enumerate(COMMON):
        for k,b in enumerate(BUDGETS):
            for l,arm in enumerate(ARMS):
                where = ids[:,j,k,l]
                freq = np.bincount(where,minlength=24)
                weighted = {name:freq@v for name,v in matrices.items()}
                cost = counts[:,j,k,l]
                labels,unique,ticks = cost.mean(0)
                head = dict(panel=p,budget=b,buyer=arm)
                def values(x):
                    g,all_correct,pairs,right,actions,steps = x
                    return dict(pairs=int(g//n),complete=all_correct/g,terminal_pairs=pairs/g,
                                terminal_accuracy=right/(2*g),tick_accuracy=actions/steps,
                                complete_count=int(all_correct),seed_pair_count=int(g))
                for m,cell in enumerate(CELLS):
                    families.append(dict(**head,family=cell,**values(v[m] for v in weighted.values())))
                for s,cells in SUITES.items():
                    indices = [CELLS.index(c) for c in cells]
                    row = values(v[indices].sum() for v in weighted.values())
                    check(row["complete_count"]==int(complete[s][where].sum()),"wrong weighted score")
                    curves.append(dict(**head,suite=s,**row,exact=int(freq[0]),exact_rate=freq[0]/n,
                                       labels=int(labels),mean_distinct_inputs=unique,mean_input_ticks=ticks,
                                       min_input_ticks=int(cost[:,2].min()),max_input_ticks=int(cost[:,2].max()),
                                       programs=int((freq>0).sum()),controller_bytes=476))
    return curves,families,complete


def failures(row,test,families,n):
    tests = dict(family=min(row["by_cell"][c] for c in families)>0,
                 crossed=row["crossed95"][0]>0,coverage=test["informative"]*10>=n,
                 share=test["win_share"] is not None and row["wins"]*5>=4*test["informative"],
                 win_lower=(test["win_lower95"] or 0)>.5,loss_upper=test["loss_upper95"]<=.05)
    check(all(tests.values())==test["consistent"],"inconsistent gate explanation")
    return " ".join(k for k,v in tests.items() if not v)


def comparisons(run, ids, counts, complete):
    results,checks,panels = [],{},[]
    selection = read(run/"selection.json")["choices"]
    n = len(ids)
    for s,cells in SUITES.items():
        report = read(run/f"{s}-contrast.json.gz")
        decisions = read(run/f"{s}-decision.json")
        focus,den = report["focus"],report["cases"]
        check(tuple(report["families"])==tuple(cells),"unknown family order")
        for j,p in enumerate(COMMON):
            d = decisions[p]
            panels.append(dict(suite=s,panel=p,focus=focus,validation_rival=selection[p]["winner"][focus],
                               guarded_both=d["consistent"]["guarded"],local_both=d["consistent"]["local"],
                               strict_guarded=d["strict"],promotion=d["promotion"]))
            for k,b in enumerate(BUDGETS[:2]):
                for label,r in report["panels"][p][str(b)].items():
                    a,z = r["candidate"],r["comparator"]
                    u,v = ARMS.index(a),ARMS.index(z)
                    test = d["gates"][str(b)][label]
                    x,y = ids[:,j,k,u],ids[:,j,k,v]
                    gap = complete[s][x]-complete[s][y]
                    check(tuple([int((gap>0).sum()),int((gap==0).sum()),int((gap<0).sum())])==
                          (r["wins"],r["ties"],r["losses"]),"unmatched seed counts")
                    check(int(gap.sum())==r["only_targeted"]-r["only_baseline"] and
                          abs(float(gap.mean()/den)-r["gain"])<1e-13,"unmatched marginal difference")
                    tt = counts[:,j,k,u,2].astype(np.int32)-counts[:,j,k,v,2]
                    same = tt==0
                    cost_equal = gap[same].mean()/den if same.any() else None
                    g = r["by_cell"]
                    diff = {c:g[c] for c in cells}
                    exact = r["exact_counts"]
                    reasons = failures(r,test,cells,n)
                    results.append(dict(suite=s,panel=p,budget=b,candidate=a,comparator=z,
                        registered_focus=a==focus,complete=r["targeted"],base_complete=r["baseline"],
                        gain=r["gain"],crossed_low=r["crossed95"][0],crossed_high=r["crossed95"][1],
                        layout_low=r["ci95"][0],layout_high=r["ci95"][1],
                        seed_low=r["seed95"][0],seed_high=r["seed95"][1],
                        worst_family=min(diff,key=diff.get),min_family=min(diff.values()),
                        max_family=max(diff.values()),id_gain=g["id"],unknown_gain=g["unknown"],
                        wins=r["wins"],ties=r["ties"],losses=r["losses"],changed_rate=test["informative"]/n,
                        **test,failed=reasons,exact_wins=exact["wins"],exact_losses=exact["losses"],
                        same_id=int((x==y).sum()),both_inexact_wins=int(((x!=0)&(y!=0)&(gap>0)).sum()),
                        both_inexact_losses=int(((x!=0)&(y!=0)&(gap<0)).sum()),
                        only_candidate_pairs=r["only_targeted"],only_comparator_pairs=r["only_baseline"],
                        seed_pairs=den*n,loo_low=r["leave_one_out_range"][0],
                        loo_high=r["leave_one_out_range"][1],mean_extra_ticks=tt.mean(),
                        equal_tick_seeds=int(same.sum()),equal_tick_gain=cost_equal))
                    if a==focus:
                        checks[s,p,b,z] = gap
    return results,checks,panels


def overlap(checks):
    rows = []
    for work,suites in WORKLOADS:
        for z in ("guarded","local","balanced","mean","myopic","peak","entropy","random"):
            for ss in (*[(s,) for s in suites],suites):
                for pp in (("pulse",),("blackout",),PRIMARY):
                    grid = np.array([checks[s,p,b,z] for s in ss for p in pp for b in (1,2)])
                    won = (grid>0).sum(axis=0)
                    lost = (grid<0).sum(axis=0)
                    rows.append(dict(workload=work,comparator=z,suites=" ".join(ss),
                                     schedules=" ".join(pp),checks=len(grid),seeds=len(won),
                                     won_all=int((won==len(grid)).sum()),won_any=int((won>0).sum()),
                                     won_some_never_lost=int(((won>0)&(lost==0)).sum()),
                                     tied_all=int(((won==0)&(lost==0)).sum()),lost_any=int((lost>0).sum()),
                                     lost_all=int((lost==len(grid)).sum())))
    return rows


def body(start,info,rows,panels,overlap_rows):
    n = len(start["config"]["seeds"])
    report = {(r["suite"],r["panel"],r["budget"],r["comparator"]):r
              for r in rows if r["registered_focus"]}
    def get(ss,pp,z):
        return [report[s,p,b,z] for s in ss for p in pp for b in (1,2)]
    def cell(r):
        sign = "pass" if r["consistent"] else "miss"
        return f"{100*r['gain']:+.3f} {sign}"
    def fraction(x):
        return f"{x:.2%}" if x is not None else "n/a"
    text = [
        "# V11 paired results",
        "",
        f"**{start['mode'].capitalize()} sample.** {n:,} seeds, {info['groups']:,} unseen pairs, "
        f"{info['episodes']:,} histories and {info['ticks']:,} reference ticks. A complete pair requires "
        "the right action at every tick of both histories. A seed wins when its controller completes "
        "more pairs than the comparator on the same suite.",
        "",
        "[Test design](../../PROTOCOL-v11.md) · [Dashboard](../../demo/sentinel.html) · "
        "[All comparisons](comparisons.csv) · [Full budget curves](curve.csv) · "
        "[All families](family.csv) · [Overlapping wins](overlap.csv) · [Decisions](decisions.csv)",
        "",
        "## Matched workloads",
        "",
        "Targeted expects two inspections before the final job. Standard uses the same planner "
        "trained for zero inspections. The active row uses the forecast fixed before the run. "
        "Positive gains favor that buyer. The other forecast also ran on every case.",
        "",
        "| Tasks | Comparison | Passes | Lowest gain (pp) | Lowest crossed endpoint (pp) | Won all eight | Tied all eight | Lost at least once |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for item in overlap_rows:
        if item["checks"]!=8:
            continue
        series = get(item["suites"].split(),PRIMARY,item["comparator"])
        summary = [item["workload"].capitalize(),item["comparator"].title(),
                   f"{sum(r['consistent'] for r in series)} / 8",
                   f"{100*min(r['gain'] for r in series):+.3f}",
                   f"{100*min(r['crossed_low'] for r in series):+.3f}",
                   *(f"{item[k]:,}" for k in ("won_all","tied_all","lost_any"))]
        text.append("| "+" | ".join(summary)+" |")
    text.extend(["","The last three columns use the **same seed** across all eight comparisons. "
        "They omit seeds that win some and tie the rest. Passing the consistency test in every row "
        "does not require any one seed to win all eight. Methods share devices and cases across checks.",
        "","## Against Guarded","","Gains and crossed 95% endpoints are percentage points (pp). "
        "Changed counts seeds with different completion totals. Share is the fraction won among those. "
        "A dash means all six conditions passed. All thresholds are applied before rounding.","",
        "| Jobs | Schedule | Replays | Buyer | Guarded | Gain | Crossed 95% | Wins / ties / losses | Changed | Share | Missed conditions |",
        "|---|---|---:|---:|---:|---:|---|---|---:|---:|---|"])
    for r in get(SUITES,PRIMARY,"guarded"):
        summary = [r["suite"].title(),r["panel"].title(),str(r["budget"]),
                   f"{r['complete']:.3%}",f"{r['base_complete']:.3%}",f"{r['gain']*100:+.3f}",
                   f"{100*r['crossed_low']:+.3f} to {100*r['crossed_high']:+.3f}",
                   " / ".join(f"{r[k]:,}" for k in ("wins","ties","losses")),
                   fraction(r["changed_rate"]),fraction(r["win_share"]),r["failed"] or "—"]
        text.append("| "+" | ".join(summary)+" |")
    text.extend(["","The conditions require gains in every family (family), a positive crossed "
        "lower endpoint (crossed), changes on at least 10% of seeds (coverage), 80% wins among changes "
        "(share), a one-sided 95% win lower bound above 50% (win_lower) and a one-sided 95% "
        "upper loss rate no higher than 5% of all seeds (loss_upper). An empty changed set has no win share.",
        "","## Forecast and objective checks","",
        "Each cell shows the gain in pp and the consistency decision for the named buyer against "
        "the specified comparator. Mean is the inspected average without the population constraints. "
        "Balanced is V10. Both forecast choices were evaluated regardless of which one was registered.","",
        "| Jobs | Schedule | Replays | Comparator | Targeted | Standard | Mean | Balanced |",
        "|---|---|---:|---|---:|---:|---:|---:|"])
    index = {(r["suite"],r["panel"],r["budget"],r["candidate"],r["comparator"]):r for r in rows}
    for s in SUITES:
        for p in PRIMARY:
            for b in (1,2):
                for z in ("guarded","local"):
                    cells = [s.title(),p.title(),str(b),z.title()]
                    cells.extend(cell(index[s,p,b,a,z]) for a in ("targeted","standard","mean","balanced"))
                    text.append("| "+" | ".join(cells)+" |")
    text.extend(["","## All schedules","",
        "Each row covers the same training seeds. Strict requires positive family gains, a positive "
        "lower crossed endpoint and outright wins on at least 80% of **all** seeds at both budgets. "
        "Promotion has additional absolute performance, margin, validation and transfer criteria. "
        "The validation rival was selected using one replay.",""])
    for s in SUITES:
        buyer = report[s,"pulse",1,"guarded"]["candidate"].title()
        text.extend([f"### {s.title()} jobs with {buyer}","",
                     "| Schedule | Guarded 1 | Guarded 2 | Local 1 | Local 2 | Validation rival | Strict | Promote |",
                     "|---|---:|---:|---:|---:|---|---|---|"])
        for panel in panels:
            if panel["suite"]!=s:
                continue
            p = panel["panel"]
            line = [p.title(),*(cell(report[s,p,b,z]) for z in ("guarded","local") for b in (1,2)),
                    panel["validation_rival"].title(),*("yes" if panel[k] else "no"
                    for k in ("strict_guarded","promotion"))]
            text.append("| "+" | ".join(line)+" |")
        text.append("")
    text.extend(["## Reading the tables","",
        "* CSV scores and gains are fractions. A gain of 0.001 means 0.1 percentage points. "
        "The comparison table reports every registered contrast, with layout-only, seed-only and "
        "crossed pointwise intervals. The three intervals reuse the same paired draws. "
        "There is no correction for multiple comparisons.",
        "* Only the long and short inspected and double and single original suites enter these "
        "gates. Other families are transfer diagnostics. The four families in each suite have equal weight. "
        "The 24 distinct exported controllers are scored once and weighted by the exact seed assignments.",
        "* The curves include budgets four and eight. Costs are charged answer calls, distinct inputs "
        "and ticks per seed including setup. The equal-tick subset is descriptive. Conditioning on this "
        "post-selection quantity can introduce bias. One replay still buys exactly two answers per arm.",
        "* Counts of seed and pair combinations describe the finite run. Never treat their product as "
        "the independent sample size. A win on a seed can contain individual pairs won by the other buyer. "
        "The family table keeps both complete and terminal scores to expose early errors.",
        ""])
    return "\n".join(text)


def generate(run,out):
    check(not out.resolve().is_relative_to(run.resolve()),"use a directory outside the run")
    cfg,ids,_ = registration(run)
    start = read(run/"start.json")
    info = read(run/"inputs.json")
    counts = costs(run,cfg,ids.shape)
    curves,families,complete = absolute(read(run/"scores.json.gz"),ids,counts)
    rows,checks,panels = comparisons(run,ids,counts,complete)
    shared = overlap(checks)
    doc = body(start,info,rows,panels,shared)
    tables = dict(curve=curves,family=families,comparisons=rows,overlap=shared,decisions=panels)
    files = {name+".csv":csv_bytes(values) for name,values in tables.items()}
    files["results.md"] = doc.encode("utf8")
    for name,data in files.items():
        existing = out/name
        check(not existing.exists() or existing.read_bytes()==data,"refusing to replace "+str(existing))
    for name,data in files.items():
        if not (out/name).exists():
            write(out/name,data)
    sizes = {k:len(v) for k,v in tables.items()}
    save_audit(out/"report.json",run,dict(receipt=digest(run/"receipt.json"),rows=sizes,
               files={f:digest(out/f) for f in files},generator=digest(Path(__file__))))
    return sizes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    opts = parser.parse_args()
    print(generate(opts.run,opts.out))
