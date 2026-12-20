"""Hold deployments and jobs fixed, integrate over two unfamiliar check banks.

All ordered pairs of settings are evaluated exactly by composition. Resample
only the observed jobs and seeds. See docs/v11-transfer-plan.md.
"""
from argparse import ArgumentParser
from pathlib import Path

import numpy as np

from challenge.domain import trace
from counterpoint.io import write
from sentinel.cohort import inspection
from tools.audit_sentinel import ROOT,SUITES,binomial,check,digest,read,registration,save_audit
from tools.audit_v2 import truth
from tools.report_sentinel import csv_bytes,failures,PRIMARY
from tools.sentinel_robustness import profiles
from tools.verify_v2 import decode

BANKS = ("recombined","retry","parity")
JOBS = ("long","short")
PLAN = ROOT/"docs/v11-transfer-plan.md"
SEED = 84126507


def script(bank,i):
    if bank=="recombined":
        return inspection(i)
    check(bank in BANKS and 0<=i<32,"unknown retry setting")
    a,b,stop,alternate,edit = [(i>>j)&1 for j in range(4,-1,-1)]
    return [b+2,a,11,4,5 if stop else 8,6+edit,11,8,6+(edit^alternate)]+(
        [10,9,12] if bank=="retry" else [11,12])


def matches(model,word):
    state = 0
    actual = bytearray()
    for event in word:
        state,y = model[state][event]
        actual.append(y)
    check(state==0,"missing reset")
    return actual==truth(word)


def agreements(tables):
    for model in tables:
        check(all(tuple(row[12])==(0,0) for row in model),"unreliable reset")
    scripts = [[script(bank,i) for i in range(32)] for bank in BANKS]
    check(len({bytes(w) for group in scripts for w in group})==96,"duplicate scripts")
    for idx,group in enumerate(scripts):
        for word in group:
            output = truth(word)
            check(output==trace(word),"independent truth mismatch")
            if idx:
                # A spent edit must ignore the next attempt.
                check(output[:-1]==truth(word[:8]+[8]+word[9:])[:-1],"retry changed a value")
    counts = np.array([[sum(matches(t,w) for w in group) for t in tables]
                       for group in scripts],dtype=np.int64)
    check(counts.shape==(3,24) and (counts[:,0]==32).all(),"reference disagreement")
    return counts


def study(ids,parts,counts,reps):
    # Columns here represent entire programs, never 24 independent trials.
    view,mult = profiles(ids)
    n = int(mult.sum())
    pools = {}
    scale = counts**2
    for suite in JOBS:
        for name in SUITES[suite]:
            raw = np.array(parts["without_checks"][name],np.int64)
            frequencies = raw[:,1]
            patterns = (raw[:,0,None]>>np.arange(24)) & 1
            full = np.array(parts["counts"][name],np.int64)[:,1]
            check((frequencies>0).all() and np.array_equal(frequencies@patterns,full)
                  and patterns[:,0].all(),"invalid job profiles")
            pools[name] = (patterns,frequencies)
    sizes = {int(x.sum()) for _,x in pools.values()}
    check(len(sizes)==1 and len(pools)==8 and sizes.pop()*8==parts["pairs"],"wrong workload")
    m = parts["pairs"]//2
    conditions = [(s,p,b,peer) for s in JOBS for p in PRIMARY for b in (1,2)
                  for peer in ("guarded","local")]
    indices = {k:(view[k[1],k[2],"targeted"],view[k[1],k[2],k[3]]) for k in conditions}
    # Each observation is a job. All 1024 alternatives stay in its conditional mean.
    denominator = 1024*n*m
    check(denominator<2**53,"unrepresentable exact numerator")
    eye = np.eye(24,dtype=np.int64)
    coefficients = {k:eye[a]-eye[z] for k,(a,z) in indices.items()}
    draws = {k:np.empty((reps,len(BANKS))) for k in conditions}
    seed_stream,*family_streams = np.random.SeedSequence(SEED).spawn(9)
    rng = np.random.default_rng(seed_stream)
    streams = {name:np.random.default_rng(s) for name,s in zip(pools,family_streams,strict=True)}
    for first in range(0,reps,256):
        size = min(256,reps-first)
        weights = rng.multinomial(n,mult/n,size=size)
        for suite in JOBS:
            totals = np.zeros((size,24),dtype=np.int64)
            for c in SUITES[suite]:
                table,freq = pools[c]
                totals += streams[c].multinomial(m//4,freq/(m//4),size=size)@table
            for k in conditions:
                if k[0]!=suite:
                    continue
                # Compress the resampled seed multiplicities by each program ID.
                delta = weights@coefficients[k]
                draws[k][first:first+size] = ((totals*delta)@scale.T)/denominator
    rows = []
    for j,bank in enumerate(BANKS):
        for k in conditions:
            suite,p,b,peer = k
            cells = SUITES[suite]
            a,z = indices[k]
            gains = {}
            aggregate = np.zeros(24,dtype=np.int64)
            for c in cells:
                table,freq = pools[c]
                absolute = (freq@table)*scale[j]
                aggregate += absolute
                gains[c] = float((absolute[a]-absolute[z])@mult)/(denominator//4)
            delta = aggregate[a]-aggregate[z]
            w = int(mult[delta>0].sum())
            l = int(mult[delta<0].sum())
            lo,hi = np.quantile(draws[k][:,j],[.025,.975]).tolist()
            gate = binomial(w,n-w-l,l,lo>0 and min(gains.values())>0)
            details = dict(by_cell=gains,crossed95=[lo,hi],wins=w,ties=n-w-l,losses=l)
            gap = int(delta@mult)/denominator
            check(abs(gap-sum(gains.values())/4)<1e-14,"family means disagree")
            rows.append(dict(bank=bank,suite=suite,panel=p,budget=b,peer=peer,seeds=n,jobs=m,
                             targeted=int(aggregate[a]@mult)/denominator,comparator=int(aggregate[z]@mult)/denominator,
                             gain=gap,low=lo,high=hi,min_family=min(gains.values()),wins=w,ties=n-w-l,losses=l,
                             **gate,failed=failures(details,gate,cells,n),
                             **{f"family_{i+1}":gains[c] for i,c in enumerate(cells)}))
    return rows


def analyze(run,parts_path,out):
    check(not out.resolve().is_relative_to(run.resolve()),"keep transfer analysis separate")
    cfg,ids,_ = registration(run)
    parts = read(parts_path)
    check(parts["receipt"]==digest(run/"receipt.json") and
          parts["checker"]==digest(ROOT/"tools/sentinel_parts.py"),"component archive mismatch")
    raw = (run/"tables.bin").read_bytes()
    tables = [decode(raw[j:j+476]) for j in range(0,len(raw),476)]
    counts = agreements(tables)
    reps = 512 if len(cfg["seeds"])==256 else 20000
    rows = study(ids,parts,counts,reps)
    table = out/"transfer.csv"
    payload = csv_bytes(rows)
    if table.exists():
        check(table.read_bytes()==payload,"transfer analysis differs")
    else:
        write(table,payload)
    result = dict(analysis="secondary",plan=digest(PLAN),checker=digest(Path(__file__)),
                  receipt=parts["receipt"],parts=digest(parts_path),seed=SEED,draws=reps,
                  programs=len(tables),cases=parts["pairs"],settings_per_job=1024,
                  script_passes=dict(zip(BANKS,counts.tolist())),table=digest(table),
                  families={key:list(SUITES[key]) for key in JOBS},results={})
    for bank in BANKS:
        passed = {peer:sum(r["consistent"] for r in rows if r["bank"]==bank and r["peer"]==peer)
                  for peer in ("guarded","local")}
        result["results"][bank] = passed
        print(bank,passed,flush=True)
    save_audit(out/"transfer.json",run,result)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ("run","parts","out"):
        parser.add_argument("--"+arg,type=Path,required=True)
    args = parser.parse_args()
    analyze(args.run,args.parts,args.out)
