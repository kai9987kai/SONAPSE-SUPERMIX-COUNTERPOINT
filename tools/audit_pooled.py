"""Independent interpretation of the paired follow-up. No acquisition code imported."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import gzip
from pathlib import Path
from random import Random
from struct import Struct
from time import perf_counter

import numpy as np

from tools.audit_sentinel import ROOT, SUITES, read, check, digest, save_audit
from tools.sentinel_wiring import Predictor, schedule, support_for, apex

BUYERS = ("pooled","targeted","standard","guarded","local","mean","balanced")
PANELS = ("pulse","blackout")
ORDER = ("long","short","double","single")
PAIRS = tuple(zip(SUITES["long"]+SUITES["short"],SUITES["double"]+SUITES["single"],strict=True))
RECORD = Struct("<"+"BBBBH"*4+"BB")
SIZE = 256


def registration(run):
    doc = read(run/"start.json")
    stamp = read(run/"receipt.json")
    seal = read(ROOT/"configs/freeze-pooled.json")
    prior = read(ROOT/"configs/freeze-v11.json")
    files = {p.relative_to(run).as_posix():digest(p) for p in run.rglob("*")
             if p.is_file() and p!=run/"receipt.json"}
    check(stamp["sha256"]==files and doc["files"]==seal["files"],"changed receipt")
    required = set(prior["files"])|{"configs/pooled.json","configs/pooled-policy.json",
        "runs/v11/receipt.json","configs/freeze-v11.json","PROTOCOL-pooled.md",
        "tools/audit_sentinel.py","tools/report_sentinel.py"}
    required.update("pooled/"+k+".py" for k in ("__init__","__main__","training",
                    "jobs","design","stats","campaign","replay"))
    check(required<=set(seal["files"]),"missing frozen file")
    for name,value in seal["files"].items():
        check(digest(ROOT/name)==value and prior["files"].get(name,value)==value,
              "changed source "+name)
    pilot = digest(ROOT/"runs/pooled-dev/receipt.json")
    check(doc["mode"] in ("development","locked") and seal["pilot"]==pilot,"wrong pilot")
    dev = doc["mode"]=="development"
    check(pilot==digest(run/"receipt.json") if dev else doc["time"]>=seal["time"],"wrong freeze")
    cfg = doc["config"]
    config = read(ROOT/"configs/pooled.json")
    expected = ((31001,512,20241377,512,256,83900241) if dev else
                (801001,65536,1749058091,32768,20000,174024385))
    n = cfg["seeds"]
    order = ("first","seeds","key","pairs_per_family","draws","bootstrap_seed")
    check(cfg==config[doc["mode"]] and tuple(cfg[k] for k in order)==expected and
          tuple(config["arms"])==BUYERS and tuple(config["panels"])==PANELS and
          config["budgets"]==[1,2] and config["controller_bytes"]==476 and
          config["setup"]==72 and config["answers_per_replay"]==2,"wrong protocol")
    fitting = read(run/"training.json")
    pin = read(run/"acquisition.json")
    blocks = {str(i):files[f"answers/{i}.bin.gz"] for i in range(cfg["first"],cfg["first"]+n,SIZE)}
    check(doc["time"]<=pin["time"]<=stamp["finished"] and pin["training"]==files["training.json"]
          and fitting["blocks"]==blocks and fitting["tables"]==files["tables.bin"]
          and fitting["setup"]==files["setup.json"] and fitting["ids"]==files["ids.bin"]
          and fitting["tables"]==digest(ROOT/"runs/v11/tables.bin")
          and fitting["assignments"]==n*28 and fitting["paid_answers"]==n*56
          and (fitting["seeds"],fitting["block"],fitting["width"])==(n,SIZE,RECORD.size)
          and fitting["shape"]==[n,2,2,7] and fitting["labels"]==[74,76]
          and tuple(fitting["arms"])==BUYERS and tuple(fitting["panels"])==PANELS,
          "training manifest or chronology")
    ids = np.fromfile(run/"ids.bin",np.uint8).reshape(n,2,2,7)
    check(ids.max()<24 and read(run/"setup.json")==apex._common,"unsupported deployment or setup")
    return cfg,ids,dev


@lru_cache(1)
def predictor():
    law = read(ROOT/"configs/pooled-policy.json")
    check(law["practice"]==read(ROOT/"configs/sentinel-policy.json")["practice"]["sha256"],
          "different practice")
    return Predictor(),law["policies"]


def pick(law,seed,panel,tag,options,guard):
    if tag not in law[panel]:
        return guard,True
    u = Random(f"sentinel/policy/1/{panel}/{seed}").randrange(1000000)
    total = 0
    candidate = None
    for i,mass in law[panel][tag]:
        check(0<=i<len(options) and mass>0,"bad public policy")
        total += mass
        if total>u and candidate is None:
            candidate = options[i]
    check(total==1000000 and candidate is not None,"invalid policy mass")
    return candidate,False


def inspect_device(model,law,seed,panel,raw,costs):
    binding,base,windows = schedule(seed,panel)
    layout,support = support_for(seed,panel,model)
    actual = model.wirings[binding]
    check(layout and not base and support & actual and support.bit_count()==4,
          "unexpected support")
    windows = windows[:4]
    menus = [model.menu(w) for w in windows]
    slots = tuple(tuple(sorted(menu)) for menu in menus)
    local = model.deployments(seed,support,menus,windows)
    protected = model.deployments(seed,support,menus,windows,local)
    guard = tuple(protected.values())
    inputs = slots,tuple(local.values()),guard
    paths,unseen = model.plan_for(seed,panel,*inputs)
    tag,options = model.catalogue(*inputs)
    paths["pooled"],missing = pick(law,seed,panel,tag,options,guard)
    check(unseen==missing,"different public menu coverage")
    # Check all four hidden alternatives, including those on unpaid branches.
    for t,a,b in paths["pooled"]:
        for k,decision in enumerate((a,b),1):
            check((local[t][k]!=t and protected[t][k]!=t) or decision==t,
                  "exact deployment lost")
    known = dict(local=local,guarded=protected,balanced=model.balanced(seed,support,menus,windows,local))
    known.update({buyer:{row[0]:row for row in tree} for buyer,tree in paths.items()})
    result = [[],[]]
    for j,buyer in enumerate(BUYERS):
        values = RECORD.unpack_from(raw,RECORD.size*j)
        queries = [values[k:k+3] for k in range(0,20,5)]
        # The public anchor and physical device are different input channels.
        # Legal coordinates must be fresh. Record any repeated word bytes
        # separately as in V11. Held-out histories all exceed seven symbols.
        labels = apex.replies(queries,binding,set())
        words = apex._anchor_words.copy()
        hypothesis = model.all
        rules = list(model.fallback.base)
        paid = set()
        ticks = sum(len(w) for w,y in apex._common)
        for i,(q,(word,y)) in enumerate(zip(queries,labels,strict=True)):
            if buyer in paths:
                proposed = model.inspected(seed,hypothesis,rules,i,menus,slots,windows,
                                            paid,support,guard,paths[buyer])
            else:
                name = "targeted" if buyer=="guarded" else buyer
                proposed = model.purchase(seed,name,hypothesis,rules,i,menus,windows,paid,support,local)
            check(proposed==q and q in windows[i] and q not in paid and values[i*5+3]==y,
                  f"{seed}/{panel}/{buyer}/{i} different paid question or answer")
            s,e,h = q
            check(len(word)<=7,"probe too long")
            words.add(bytes(word))
            paid.add(q)
            hypothesis &= model.votes[q][y-1]
            rules[e] &= model.fallback.codes[s,h][y-1]
            ticks += len(word)
            check(hypothesis & actual and hypothesis.bit_count()==values[i*5+4],
                  "survivors inconsistent with transcript")
            if i%2:
                k = i//2
                chosen = model.choose(hypothesis)
                idx = model.registry[model.table(chosen,binding)]
                check(idx==values[-2+k] and 1<<chosen==known[buyer][actual][1+k],
                      "different physical controller or orientation")
                result[k].append(idx)
                costs[0,k,j] += ticks
                costs[1,k,j] += len(words)
    return bytes(result[0]+result[1]),int(missing)


def inspect_block(job):
    run,first = job
    model,law = predictor()
    check(b"".join(model.registry)==(run/"tables.bin").read_bytes(),"wrong table order")
    data = memoryview(gzip.decompress((run/f"answers/{first}.bin.gz").read_bytes()))
    width = len(BUYERS)*RECORD.size
    check(len(data)==SIZE*len(PANELS)*width,"truncated or surplus data")
    ticks = np.zeros((2,2,2,len(BUYERS)),np.int64)
    tables = bytearray()
    absent = 0
    for index in range(SIZE*2):
        panel = index%2
        ids,fallback = inspect_device(model,law,first+index//2,PANELS[panel],
                                      data[index*width:(index+1)*width],ticks[panel])
        absent += fallback
        tables.extend(ids)
    return bytes(tables),ticks,absent


def purchases(run,cfg,ids,workers):
    work = [(run,k) for k in range(cfg["first"],cfg["first"]+cfg["seeds"],SIZE)]
    cost = np.zeros((2,2,2,len(BUYERS)),np.int64)
    fallback = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,(raw,ticks,absent) in enumerate(pool.map(inspect_block,work)):
            check(raw==ids[SIZE*i:SIZE*(i+1)].tobytes(),"reconstructed deployment mismatch")
            cost += ticks
            fallback += absent
            if (i+1)%8==0 or i+1==len(work):
                print("Checked",(i+1)*SIZE,"of",cfg["seeds"],"devices",flush=True)
    check(cost[:,0].tolist()==read(run/"training.json")["ticks"],"reconstructed costs differ")
    return dict(answers=int(ids.size*2),deployments=int(ids.size),unlisted_menus=fallback,
                exact_protection_checks=cfg["seeds"]*2*4*2,ticks=cost[:,0].tolist(),
                summed_distinct_words=cost[:,1].tolist())


def native(run,cfg,ids,folder,workers):
    from tools import native_sentinel as c
    build,exe,lookup,permutation = c.native_frontier.verify_build(folder)
    raw = (run/"tables.bin").read_bytes()
    tables = [raw[i:i+476] for i in range(0,len(raw),476)]
    check(len(tables)==24 and [not c.product(c.decode(p))[1] for p in tables]==[True]+[False]*23,
          "unexpected reference product")
    totals = read(run/"scores.json.gz")
    report = {}
    resumes = 0
    for pair in PAIRS:
        for name in pair:
            spec = (name,(name,),cfg["pairs_per_family"])
            resume = name in (PAIRS[0][0],PAIRS[4][1])
            row,stats = c.check_block(run,spec,tables,exe,lookup,permutation,workers,resume=resume)
            check([s[name] for s in stats]==totals[name],"different native totals")
            report[name] = row
            resumes += 48*resume
            print("Checked",name,row["groups"],"pairs",flush=True)
    return dict(target=build["compiler"]["target"],programs=24,assignments=int(ids.size),
                binary=digest(exe),lookup=digest(lookup),build=digest(folder/"parity.json"),
                native_checker=digest(Path(c.__file__)),views=["canonical","R1"],traces=report,
                pairs=sum(s["groups"] for s in report.values()),ticks=sum(s["ticks"] for s in report.values()),
                compared_steps=48*sum(s["steps"] for s in report.values()),fresh_process_resumes=resumes)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("buyers","jobs","intervals","native"))
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--workers",type=int,choices=(1,2,3,4),default=1)
    parser.add_argument("--native",type=Path)
    args = parser.parse_args()
    if bool(args.native)!=(args.mode=="native"):
        parser.error("provide --native only in native mode")
    started = perf_counter()
    run = args.run.resolve()
    cfg,ids,dev = registration(run)
    if args.mode=="buyers":
        results = purchases(run,cfg,ids,args.workers)
        extra = ROOT/"tools/sentinel_wiring.py"
    elif args.mode=="native":
        results = native(run,cfg,ids,args.native,args.workers)
        extra = ROOT/"tools/native_sentinel.py"
    else:
        from tools import pooled_statistics as stats
        results = (stats.jobs(run,cfg,dev) if args.mode=="jobs" else stats.analysis(run,cfg,ids))
        extra = Path(stats.__file__)
    record = dict(format="counterpoint.pooled.audit.v1",mode=args.mode,receipt=digest(run/"receipt.json"),
                  checker=digest(Path(__file__)),extra=digest(extra),**results)
    save_audit(args.out,run,record)
    print(args.mode,round(perf_counter()-started,2),"s")
