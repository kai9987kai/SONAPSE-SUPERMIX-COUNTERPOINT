"""Exercise every Pooled plan with recorded answers and all other supported wirings."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from prepared_pooled import Plan,prepare
from tools.audit_pooled import (PANELS,BUYERS,RECORD,SIZE,ROOT,apex,check,digest,pick,predictor,
                               read,registration,save_audit,schedule,support_for)
from tools.check_prepared import recorded_setup
from tools.sentinel_mounts import public


def validate(data,model,law,seed,panel,paid):
    plan = Plan(data,sha256(data).hexdigest(),seed,panel,trusted_layout=True)
    binding,base,windows = schedule(seed,panel)
    layout,support = support_for(seed,panel,model)
    check(not base and plan.order==tuple(layout) and plan.setup==tuple(y for w,y in apex._common),
          "unexpected prepared setup")
    menus = [model.menu(w) for w in windows[:4]]
    slots = tuple(tuple(sorted(m)) for m in menus)
    local = model.deployments(seed,support,menus,windows)
    guard = tuple(model.deployments(seed,support,menus,windows,local).values())
    key,options = model.catalogue(slots,tuple(local.values()),guard)
    decisions,_ = pick(law,seed,panel,key,options,guard)
    expected = {t:(a,b) for t,a,b in decisions}
    visited = set()
    actual = bytearray()
    for wiring in public(seed,panel):
        answers = []
        truth = model.wirings[wiring]
        remaining = model.all
        for i in range(5):
            visited.add("".join(map(str,answers)))
            step = plan.step(answers)
            check(step.remaining==remaining.bit_count(),"wrong survivor count")
            if i in (2,4):
                index = model.choose(remaining)
                check(1<<index==expected[truth][i//2-1] and
                      step.cpt1==model.table(index,tuple(range(9))),"controller or policy disagreement")
                if wiring==binding:
                    actual.append(model.registry[model.table(index,binding)])
            else:
                check(step.cpt1 is None,"premature controller")
            if i==4:
                check(step.coordinate is None,"excess question")
                break
            q = step.coordinate
            check(q in windows[i],"test unavailable")
            (word,y), = apex.replies((q,),wiring,set())
            check(word==list(step.word) and word[step.device_tick-1]==q[1],"wrong physical input")
            remaining &= model.votes[q][y-1]
            if wiring==binding:
                check(paid[5*i:5*i+5]==(*q,y,remaining.bit_count()),"plan differs from paid branch")
            answers.append(y)
    check(tuple(actual)==paid[-2:] and visited==set(json.loads(data)["nodes"]),"unverified branch")
    return actual,len(visited)


def verify_block(job):
    run,start = job
    model,law = predictor()
    common = read(run/"setup.json")
    file = run/f"answers/{start}.bin.gz"
    raw = gzip.decompress(file.read_bytes())
    plans = sha256()
    assignments = bytearray()
    nodes = 0
    sizes = []
    for i in range(SIZE*2):
        seed,panel = start+i//2,PANELS[i%2]
        data = prepare(recorded_setup(common),seed,panel,trusted_layout=True)
        plans.update(sha256(data).digest())
        sizes.append(len(data))
        paid = RECORD.unpack_from(raw,i*len(BUYERS)*RECORD.size)
        controllers,count = validate(data,model,law,seed,panel,paid)
        nodes += count
        assignments.extend(controllers)
    return bytes(assignments),plans.digest(),nodes,min(sizes),max(sizes)


def audit(run,workers):
    cfg,ids,_ = registration(run)
    jobs = [(run,i) for i in range(cfg["first"],cfg["first"]+cfg["seeds"],SIZE)]
    nodes,lo,hi = 0,1<<30,0
    result = sha256()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,(raw,pin,count,low,high) in enumerate(pool.map(verify_block,jobs)):
            check(raw==ids[i*SIZE:(i+1)*SIZE,:,:,0].tobytes(),"different assignments")
            result.update(pin)
            nodes += count
            lo,hi = min(lo,low),max(hi,high)
            if (i+1)%8==0 or i+1==len(jobs):
                print("Verified",(i+1)*SIZE*2,"plans",flush=True)
    n = 2*cfg["seeds"]
    return dict(format="counterpoint.pooled.field.v1",receipt=digest(run/"receipt.json"),
                reader=digest(ROOT/"prepared_pooled.py"),checker=digest(Path(__file__)),
                audit=digest(ROOT/"tools/audit_pooled.py"),plans=n,prefixes=nodes,block=SIZE,
                installed_tables=2*n,all_placement_tables=8*n,plan_blocks=result.hexdigest(),
                smallest=lo,largest=hi)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--workers",type=int,choices=(1,2,3,4),default=1)
    args = parser.parse_args()
    start = perf_counter()
    output = audit(args.run.resolve(),args.workers)
    save_audit(args.out,args.run,output)
    print(output["all_placement_tables"],"controllers checked in",round(perf_counter()-start,2),"s")
