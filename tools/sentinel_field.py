"""Replay the portable V11 reader on every trusted installation and public branch.

Use recorded setup answers only at preparation. Exercise the reader first with
the paid transcripts, then independently with synthetic wiring permutations.
No new deployment or acquisition enters the study. Never save the full plan bank.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter

from challenge.domain import trace
from counterpoint.export import decode,encode
from horizon.campaign import translate
from prepared_sentinel import PANELS,WORKLOADS,Plan,prepare,probe_word
from tools.audit_sentinel import ARMS,COMMON,ROOT,check,digest,read,registration,save_audit
from tools.check_prepared import inspect,recorded_setup
from tools.sentinel_mounts import SCHEDULED,checked,public,worker


@lru_cache(1)
def registry(run):
    raw = (run/"tables.bin").read_bytes()
    return {raw[i:i+476]:i//476 for i in range(0,len(raw),476)}


@lru_cache(1024)
def index(run,blob,key):
    """Canonicalization is used only after choosing the question and controller."""
    return registry(run)[encode(translate(decode(blob),key))]


@lru_cache(4096)
def response(s,e,j):
    return trace(probe_word((s,e),j))[-1]


def inspect_branch(plan,wiring,run,seen):
    prefix = ""
    programs = []
    answers = []
    for i in range(5):
        seen.add(prefix)
        step = plan.step(answers)
        if i in (2,4):
            programs.append(index(run,step.cpt1,wiring))
        else:
            check(step.cpt1 is None,"early table")
        if i==4:
            check(step.coordinate is None,"late question")
            break
        s,e,j = step.coordinate
        y = response(s,wiring[e],j)
        answers.append(y)
        prefix += str(y)
    return bytes(programs)


def replay(job):
    run,seed,mounted = job
    record = read(run/f"seeds/{seed}.json.gz")
    check(record["seed"]==seed,"wrong seed")
    _,physical = worker()
    assignments,plans = bytearray(),sha256()
    sizes = []
    nodes = 0
    for panel in PANELS:
        log = record["logs"][panel]
        raw = prepare(recorded_setup(log["common"]),seed,panel,trusted_layout=True)
        pin = sha256(raw)
        plans.update(pin.digest())
        sizes.append(len(raw))
        doc = json.loads(raw)
        for mode,method in WORKLOADS.items():
            plan = Plan(raw,pin.hexdigest(),seed,panel,workload=mode,trusted_layout=True)
            check(list(plan.order)==log["layout"] and plan.setup==tuple(y for w,y in log["common"]),
                  "wrong setup")
            # Only answers to the requested questions advance the reader.
            tables = inspect(plan,log["arms"][method])
            assignments.extend(index(run,blob,tuple(log["bindings"])) for blob in tables)
            if panel not in SCHEDULED:
                continue
            visited = set()
            for j,key in enumerate(public(seed,panel)):
                offset = (SCHEDULED.index(panel)*4+j)*9
                check(mounted[offset]==physical[key],"wrong public orientation")
                pos = offset+(3 if mode=="inspected" else 5)
                controllers = inspect_branch(plan,key,run,visited)
                check(controllers==mounted[pos:pos+2],"counterfactual reader disagreement")
            check(visited==set(doc["paths"][mode]),"unvisited prefix")
            nodes += len(visited)
    return bytes(assignments),plans.digest(),min(sizes),max(sizes),nodes


def audit(run,placements,workers):
    cfg,ids,_ = registration(run)
    mounted = checked(placements,run,ids)
    wanted = [(list(COMMON).index(p),b,ARMS.index(arm))
              for p in PANELS for arm in WORKLOADS.values() for b in (0,1)]
    target = ids[:,*zip(*wanted)]
    n = len(ids)
    check(target.shape==(n,4*len(PANELS)),"invalid table index")
    fingerprint = sha256()
    smallest,largest,total = 1<<30,0,0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = ((run,s,x.tobytes()) for s,x in zip(cfg["seeds"],mounted,strict=True))
        for i,(raw,pin,low,high,nodes) in enumerate(pool.map(replay,jobs,chunksize=8)):
            check(raw==target[i].tobytes(),f"wrong installed table on seed {cfg['seeds'][i]}")
            smallest,largest,total = min(smallest,low),max(largest,high),total+nodes
            fingerprint.update(pin)
            if not (i+1)%512:
                print("Verified field plans for",i+1,"of",n,"seeds",flush=True)
    return dict(format="counterpoint-v11-field",receipt=digest(run/"receipt.json"),
                checker=digest(Path(__file__)),reader=digest(ROOT/"prepared_sentinel.py"),
                placements=digest(placements),plan_hashes_sha256=fingerprint.hexdigest(),
                seeds=n,panels=list(PANELS),workloads=list(WORKLOADS),plans=n*len(PANELS),
                smallest_bytes=smallest,largest_bytes=largest,installed_tables=int(target.size),
                hypothetical_schedules=list(SCHEDULED),hypothetical_prefixes=total,
                hypothetical_tables=n*len(SCHEDULED)*4*2*2)


if __name__=="__main__":
    for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[key]="1"
    parser = ArgumentParser(description=__doc__)
    for option in ("run","placements","out"):
        parser.add_argument("--"+option,type=Path,required=True)
    parser.add_argument("--workers",type=int,choices=range(1,5),default=2)
    args = parser.parse_args()
    started = perf_counter()
    result = audit(args.run.resolve(),args.placements,args.workers)
    save_audit(args.out,args.run,result)
    print("Matched",result["installed_tables"],"installed tables and",result["hypothetical_tables"],
          "hypothetical deployments in",round(perf_counter()-started,2),"s")
