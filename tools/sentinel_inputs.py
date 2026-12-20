"""Parse all V11 cases without invoking a V11 task generator or the learner."""
from argparse import ArgumentParser
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from tools import audit_balance as previous
from tools import audit_delta as single
from tools.audit_v2 import dataset,truth
from tools.audit_sentinel import ROOT,SUITES,CHECKS,read,digest,check,registration,save_audit,shard_names


def groups(path):
    """Read a minified array of flat objects without a large decoded object tree."""
    with gzip.open(path,"rb") as f:
        check(f.read(1)==b"[","expected JSON array")
        pending = b""
        while chunk:=f.read(1<<20):
            pending += chunk
            at = pending.rfind(b"},")
            if at>=0:
                yield from json.loads(b"["+pending[:at+1]+b"]")
                pending = pending[at+2:]
            check(len(pending)<65536,"unrecognized history encoding")
        yield from json.loads(b"["+pending)


def constituents(g):
    x,y = map(bytes,g["words"])
    yield x
    yield y
    if g["cell"] in (*previous.PRIMARY,*CHECKS):
        first,*_,tail = x.split(b"\x0c")
        if g["cell"] not in SUITES["short"]:
            yield first
        yield tail
        yield y.rsplit(b"\x0c",1)[-1]


def check_id(script):
    """Decode by structure, including the case of a single coalesced delay."""
    check(8<=len(script)<=11 and script[:5] in (bytes([0,3,9,10,4]),bytes([1,2,9,10,4]))
          and script[-3:] in (bytes([6,9,10]),bytes([7,9,10])),"bad inspection syntax")
    gap = script[5:-3]
    parts = gap.split(b"\x05")
    if len(parts)==2:
        check(all(x in (b"",b"\x08") for x in parts),"invalid cancellation")
        high,low = map(len,parts)
    else:
        check(not set(gap)-{8} and len(gap)<=3,"invalid edit delay")
        high,low = divmod(len(gap),2)
    return script[0]*16+high*8+(len(parts)-1)*4+low*2+script[-3]-6


def inspections(name,items,pairs,seen):
    long = name in SUITES["long"]
    end = single.PRIMARY[CHECKS.index(name)%4]
    suffixes,scenarios = [],set()
    earlier = {c:{} for c in single.PRIMARY}
    checks = Counter()
    for i,(_,((x,a),(y,b))) in enumerate(pairs):
        check(a[:-1]==b[:-1] and len(x)==len(y),"early cue")
        job = x.split(b"\x0c")
        check(len(job)==3+long and x.rsplit(b"\x0c",1)[0]==y.rsplit(b"\x0c",1)[0],
              "different inspection prefixes")
        one,two,tail = job[-3:]
        code = (i%32,check_id(one),check_id(two))
        check(code not in scenarios,"repeated check crossing")
        scenarios.add(code)
        checks[code[1]] += 1
        checks[code[2]] += 1
        suffixes.append((end,((tail,a[-len(tail):]),(y[-len(tail):],b[-len(tail):]))))
        for word in (tail,y[-len(tail):]):
            check(word not in seen and 120<=len(word)<=127,"repeated or invalid tail")
            seen.add(word)
        if long:
            first = job[0]
            check(first not in seen and 120<=len(first)<=127,"bad first job")
            seen.add(first)
            pre = single.PRIMARY[i>>5&3]
            j = ((i&31)<<8)+(i>>7)
            delay = (8,16,32,64)[j%4]
            check(j not in earlier[pre] and first[-delay-1:-1]==bytes([8])*delay,"predecessor stratum")
            twin = previous.other_member(first,pre,j,delay)
            labels = truth(twin)
            correct = a[:len(first)]
            check(correct[:-1]==labels[:-1] and correct[-1]!=labels[-1],"bad predecessor contrast")
            earlier[pre][j] = (pre,((first,correct),(twin,labels)))
    single.inspect_pairs(end,items,suffixes)
    if len(items)==32768:
        check(len(scenarios)==32768 and dict(checks)==dict.fromkeys(range(32),2048),
              "missing factorial combinations")
        if long:
            specs = [{"delay":(8,16,32,64)[i%4]} for i in range(8192)]
            for pre,by in earlier.items():
                check(len(by)==8192,"wrong precursor count")
                single.inspect_pairs(pre,specs,[by[j] for j in range(8192)])
    return len(scenarios)


class History:
    """Use a block-local exact index and a global 256-bit fingerprint index."""
    def __init__(self):
        self.seen = set()
        self.fresh = bytearray()
        self.earlier = bytearray()

    def __contains__(self,x):
        return x in self.seen

    def add(self,word):
        check(len(word)>7 and word[0]!=12,"possible overlap with queries or RESET practice")
        self.seen.add(word)
        self.fresh.extend(sha256(word).digest())

    def load(self,path):
        for g in groups(path):
            for word in constituents(g):
                self.earlier.extend(sha256(word).digest())

    def validate(self,run,dev):
        for k in range(2,11):
            folder = ROOT/f"runs/v{k}"
            seals = read(folder/"receipt.json")["sha256"]
            for split in ("development","validation","locked"):
                path = folder/(split+".json.gz")
                check(seals[path.name]==digest(path),"old archive mismatch")
                self.load(path)
        if not dev:
            folder = ROOT/"runs/v11-dev"
            check(digest(folder/"receipt.json")==read(ROOT/"configs/freeze-v11.json")["development"],
                  "pilot mismatch")
            seals = read(folder/"receipt.json")["sha256"]
            for name in ["development",*(x[0] for x in shard_names(True))]:
                path = folder/"inputs"/(name+".json.gz")
                check(seals["inputs/"+path.name]==digest(path),"pilot tasks changed")
                self.load(path)
        old = np.frombuffer(self.earlier,"V32")
        new = np.frombuffer(self.fresh,"V32")
        new.sort()
        check(np.all(new[1:]!=new[:-1]),"repeated across splits or shards")
        for i in range(0,len(old),16384):
            part = old[i:i+16384]
            check(not (new[new.searchsorted(part).clip(max=len(new)-1)]==part).any(),
                  "prior episode or job reused")
        evidence = read(run/"inputs.json")["distinct"]
        check(evidence["fresh_distinct"]==len(new) and evidence["sha256"]==sha256(new).hexdigest()
              and evidence["prior_entries"]==len(old)+32768+524288,"wrong fingerprint counts")
        return dict(distinct=len(new),older=len(old),sha256=sha256(new).hexdigest())

def audit(run):
    cfg,_,_ = registration(run)
    dev = read(run/"start.json")["mode"]=="development"
    validation = "development" if dev else "validation"
    index = History()
    reports = {}
    blocks = [(validation,("id","unknown"),cfg[validation]["n"]),*shard_names(dev)]
    for name,columns,n in blocks:
        archive = run/"inputs"/(name+".json.gz")
        records = groups(archive)
        pairs = ticks = crossings = 0
        for c in columns:
            index.seen.clear()
            items = [next(records) for _ in range(n)]
            check(all(r["cell"]==c for r in items),"unexpected task order")
            alias = "unknown" if c in (*previous.MISSING,"unfilled","absent") else c
            examples = dataset((dict(g,cell=alias) for g in items),n,(alias,),index)
            pairs += n
            ticks += sum(len(w) for g in items for w in g["words"])
            if c in CHECKS:
                crossings += inspections(c,items,examples,index)
            elif c in previous.PRIMARY:
                previous.inspect_jobs(c,items,examples,index)
            elif c in single.PRIMARY:
                single.inspect_pairs(c,items,examples)
            elif c in previous.v8.PRIMARY:
                for _,((x,a),(y,b)) in examples:
                    check(previous.v8.dense(x) and previous.v8.dense(y) and a[:-1]==b[:-1],"V8 task")
            del items,examples
        check(next(records,None) is None,"too many cases")
        saved = read(archive.with_suffix("").with_suffix(".audit.json"))
        check(saved["groups"]==pairs and saved["ticks"]==ticks and saved["episodes"]==2*pairs,
              "input count mismatch")
        reports[name] = dict(pairs=pairs,ticks=ticks,ordered_checks=crossings)
        print("Independently parsed",name,pairs,flush=True)
    totals = index.validate(run,dev)
    return dict(files=reports,history=totals,receipt=digest(run/"receipt.json"),
                checker=digest(Path(__file__)),audited_scenarios=sum(x["ordered_checks"]
                for x in reports.values()))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    start = perf_counter()
    details = audit(args.run)
    save_audit(args.out,args.run,details)
    print("Verified",details["history"]["distinct"],"distinct words and jobs in",
          round(perf_counter()-start,2),"s")
