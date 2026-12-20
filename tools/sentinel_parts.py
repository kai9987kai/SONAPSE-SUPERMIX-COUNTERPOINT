"""Score identical terminal jobs in isolation and reassemble every V11 case byte.

An auxiliary analysis on fixed predictions. Does not modify campaign decisions.
"""
import argparse
from collections import Counter
import csv
import gzip
from io import StringIO
from itertools import islice
from pathlib import Path
from time import perf_counter

import numpy as np

from counterpoint.io import write
from frontier.cohort import Batch
from tools.audit_sentinel import (ARMS,BUDGETS,COMMON,CHECKS,SUITES,registration,read,
                                  check,digest,save_audit,shard_names)
from tools.sentinel_inputs import groups,check_id
from tools.verify_v2 import decode

COLUMNS = ("tail","no_checks","one_check","two_checks","checks_without_predecessor",
           "first_failure_predecessor","first_failure_check_a","first_failure_check_b",
           "first_failure_tail","late_members")


def inspection_records(tables):
    """Recover exact member offsets for each of the 32 public scripts."""
    scripts = {}
    for bit in (0,1):
        for gap in ([],[8],[8]*2,[8]*3,[5],[8,5],[5,8],[8,5,8]):
            for edit in (6,7):
                code = [bit,3-bit,9,10,4]+gap+[edit,9,10]
                scripts[check_id(bytes(code))] = code
    batch = Batch([dict(cell="check",words=[scripts[i]]*2) for i in range(32)])
    offsets = np.stack([batch.score(t)[1][:,0,1] for t in tables]).astype(np.int64)
    return offsets,batch.lengths[:,0]+1


def isolate(group):
    x,y = map(bytes,group["words"])
    bits = x.split(b"\x0c")
    check(len(bits) in (3,4) and bits[:-1]==y.split(b"\x0c")[:-1],"unpaired components")
    a,b,last = bits[-3:]
    first = list(bits[0]) if len(bits)==4 else None
    partner = y.rsplit(b"\x0c",1)[-1]
    return first,check_id(a),check_id(b),[list(last),list(partner)]


def measure(chunk,archived,controllers,lookup,lengths,totals,long):
    jobs = list(map(isolate,chunk))
    first = Batch([dict(cell="first",words=[x,x]) for x,_,_,_ in jobs]) if long else None
    terminal = Batch([dict(cell="last",words=words) for *_,words in jobs])
    a,b = np.array([(i,j) for _,i,j,_ in jobs]).T
    initial = first.lengths[:,0]+1 if long else np.zeros(len(chunk),np.int64)
    center = initial+lengths[a]
    start = center+lengths[b]
    profile = np.zeros(len(chunk),np.uint32)
    for i,t in enumerate(controllers):
        x = first.score(t)[1][:,0,1].astype(np.int64) if long else np.full(len(chunk),-1)
        y,z = lookup[i,a],lookup[i,b]
        final = terminal.score(t)[1].astype(np.int64)
        late = final[:,:,1]
        position = np.where(late<0,65535,late+start[:,None])
        for err,offset in ((z,center),(y,initial),(x,0)):
            position = np.where((err<0)[:,None],position,(err+offset)[:,None])
        reconstructed = np.stack([final[:,:,0],position],axis=2)
        check(np.array_equal(reconstructed,archived[i]),"component labels or offsets do not compose")
        p,q,r,s = x<0,y<0,z<0,(late<0).all(1)
        joins = [s,p&s,p&q&s,p&q&r&s,q&r&s,~p,p&~q,p&q&~r,p&q&r&~s,
                 (position>=255)&(position<65535)]
        totals[i] += np.array([v.sum() for v in joins],np.int64)
        profile |= (p&s).astype(np.uint32)<<i
    return profile


def parts(run):
    cfg,ids,_ = registration(run)
    tables = (run/"tables.bin").read_bytes()
    controllers = [decode(tables[i:i+476]) for i in range(0,len(tables),476)]
    offsets,lengths = inspection_records(controllers)
    scores = read(run/"scores.json.gz")
    counts = {cell:np.zeros((24,len(COLUMNS)),np.int64) for cell in CHECKS}
    joint = {c:Counter() for c in CHECKS}
    total = 0
    dev = read(run/"start.json")["mode"]=="development"
    for name,columns,n in shard_names(dev):
        if len(columns)!=1:
            continue
        cell = columns[0]
        data = gzip.decompress((run/"cases"/(name+".bin.gz")).read_bytes())
        archived = np.frombuffer(data,"<u2").reshape(24,n,2,2)
        records = groups(run/"inputs"/(name+".json.gz"))
        for start in range(0,n,4096):
            chunk = list(islice(records,4096))
            check(len(chunk)==min(n-start,4096),"incomplete part")
            profiles = measure(chunk,archived[:,start:start+len(chunk)],controllers,offsets,lengths,
                               counts[cell],cell in SUITES["long"])
            joint[cell].update(profiles.tolist())
        check(next(records,None) is None,"trailing input")
        total += n
        print("Recomposed",name,n*24,"pair records",flush=True)
    output = StringIO()
    writer = csv.writer(output,lineterminator="\n")
    writer.writerow(["suite","panel","budget","arm","seed_pairs",*COLUMNS,"added_check_loss_pp",
                     "combined_loss_pp","check_a_loss_pp","check_b_loss_pp"])
    for cell,by in counts.items():
        check([v[cell]["complete"] for v in scores]==by[:,3].tolist(),"wrong job totals")
        check((by[:,5:9].sum(axis=1)+by[:,3]==scores[0][cell]["groups"]).all(),"wrong decomposition")
        check((np.diff(by[:,:4],axis=1)<=0).all(),"deleting checks should never hurt")
    for suite in ("long","short"):
        values = sum(counts[c] for c in SUITES[suite])
        n = len(ids)*sum(scores[0][c]["groups"] for c in SUITES[suite])
        for i,p in enumerate(COMMON):
            for k,b in enumerate(BUDGETS):
                for j,arm in enumerate(ARMS):
                    hist = np.bincount(ids[:,i,k,j],minlength=24)
                    row = (hist@values).tolist()
                    writer.writerow([suite,p,b,arm,n,*row,*[100*(row[a]-row[z])/n
                                     for a,z in ((1,3),(0,3),(1,2),(2,3))]])
    report = dict(receipt=digest(run/"receipt.json"),checker=digest(Path(__file__)),pairs=total,
                  program_pairs=total*24,reconstructed_members=total*48,columns=list(COLUMNS),
                  counts={k:v.tolist() for k,v in counts.items()},
                  without_checks={c:[list(x) for x in sorted(v.items())] for c,v in joint.items()})
    for cell,rows in joint.items():
        for i,count in enumerate(counts[cell][:,1]):
            check(sum(v for mask,v in rows.items() if mask & (1<<i))==count,"joint profile mismatch")
    return report,output.getvalue().encode()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    check(not args.out.resolve().is_relative_to(args.run.resolve()),"choose a separate output")
    start = perf_counter()
    report,content = parts(args.run)
    save_audit(args.out/"parts.json",args.run,report)
    target = args.out/"parts.csv"
    if target.exists():
        check(target.read_bytes()==content,"existing component report differs")
    else:
        write(target,content)
    print("Verified",report["reconstructed_members"],"members in",round(perf_counter()-start,2),"s")
