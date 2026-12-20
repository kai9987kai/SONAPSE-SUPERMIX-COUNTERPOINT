"""C99 playback of both views, all V11 controllers and every validation and test tick.

The combination of a product proof for table zero and a direct wire check for
each native transition gives the reference trace. No campaign scorer is used.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from tools import native_frontier, parity
from tools.sentinel_inputs import groups
from tools.audit_sentinel import (check, digest, read, registration, shard_names, save_audit,
                                  ARMS, BUDGETS, COMMON)
from tools.verify_v2 import decode,product

CHUNK = 4096


def streams(path,columns,n,permutation):
    sizes = []
    stream = bytearray()
    for i,g in enumerate(groups(path)):
        check(i<len(columns)*n,"extra pairs")
        x,y = g["words"]
        check(g["cell"]==columns[i//n] and len(x)==len(y) and 1<=len(x)<=279,
              "unexpected input order or length")
        for word in (x,y):
            sizes.append(len(word))
            stream.append(12)
            stream.extend(word)
    check(len(sizes)==2*len(columns)*n,"expected pairs")
    lengths = np.array(sizes,np.int64)
    ends = np.cumsum(lengths+1)
    starts = ends-lengths
    events = np.frombuffer(stream,np.uint8)
    check(len(events)==ends[-1] and events.max()<13,"invalid event stream")
    # Restart the two alternating R1 variants at each explicit leading reset.
    coded = np.array(permutation,np.uint8)[events]*4+1
    for i in range(0,len(starts),CHUNK):
        a,b = starts[i:i+CHUNK]-1,ends[i:i+CHUNK]
        parity_bit = np.arange(b[-1]-a[0],dtype=np.uint8)&1
        parity_bit ^= np.repeat(((a-a[0])&1).astype(np.uint8),b-a)
        coded[a[0]:b[-1]] += parity_bit
    return starts,ends,events,coded


def direct(table,raw,events,starts,ends,truth):
    """Every edge is checked including the successor state at all interior resets."""
    check(len(raw)==2*len(events),"short native response")
    actual = np.frombuffer(raw,"<u2")
    states = np.frombuffer(raw,np.uint8)[::2]
    check(states.max()<18,"state out of range")
    index = events.copy()
    index[1:] += 13*states[:-1]
    expected = np.frombuffer(table,"<u2",offset=8)[index]
    check(np.array_equal(actual,expected),"CPT1 state or action mismatch")
    check(not actual[starts-1].any(),"invalid RESET")
    outputs = np.frombuffer(raw,np.uint8)[1::2]
    errors = outputs!=truth
    wrong = np.flatnonzero(errors)
    at = np.append(wrong,len(events))[np.searchsorted(wrong,starts)]
    offsets = np.where(at<ends,at-starts,65535)
    records = np.column_stack((outputs[ends-1],offsets)).astype("<u2")
    misses = np.add.reduceat(errors,starts-1,dtype=np.int64)
    return records,misses


def summarize(cases,errors,lengths,truth,columns,n):
    """Aggregate the independently observed results per pair and family."""
    hits = cases[:,0]==truth
    full = cases[:,1]==65535
    check(np.array_equal(full,errors==0),"first mismatch location")
    def number(values):
        return values.reshape(len(columns),-1).sum(axis=1).tolist()
    metrics = dict(groups=[n]*len(columns),successes=number(hits.reshape(-1,2).all(1)),
                   complete=number(full.reshape(-1,2).all(1)),correct=number(hits),
                   unknown_correct=number(hits & (truth==3)),unknown_total=number(truth==3),
                   false_abstain=number((~hits) & (cases[:,0]==3)),
                   tick_correct=number(lengths-errors),ticks=number(lengths))
    return {c:{field:nums[i] for field,nums in metrics.items()} for i,c in enumerate(columns)}


def restart(exe,folder,table,events,r1,lookup,split_at):
    """Resume in a fresh OS process and compare both parts to uninterrupted C99."""
    path = folder/"run.cpt"
    path.write_bytes(table)
    sizes = []
    for name,stream,lut in (("plain",events,"-"),("rendered",r1,lookup)):
        feed = folder/(name+".bin")
        feed.write_bytes(stream)
        checkpoint = folder/"pause.cps"
        pieces = [folder/(part+".out") for part in ("full","prefix","tail")]
        for filename,options in zip(pieces,([],["--save",str(split_at),checkpoint],
                                             ["--resume",checkpoint]),strict=True):
            parity.invoke([exe,path,feed,filename,lut,*options])
        first,second = (f.read_bytes() for f in pieces[1:])
        check(len(first)==2*split_at and len(checkpoint.read_bytes())==13 and
              pieces[0].read_bytes()==first+second and len(first+second)==2*len(stream),
              "native checkpoint did not resume")
        sizes.append(sha256(first+second).hexdigest())
    check(sizes[0]==sizes[1],"native resume differs across views")
    return sizes[0]


def check_block(run,spec,programs,exe,lookup,permutation,workers,validation=False,resume=False):
    name,columns,n = spec
    inputs = run/"inputs"/(name+".json.gz")
    starts,ends,events,raw = streams(inputs,columns,n,permutation)
    if validation:
        stored = read(run/"selection.json")["scores"]
        reference = stored[0]
        archive = None
    else:
        casefile = run/"cases"/(name+".bin.gz")
        info = read(casefile.with_suffix(".json"))
        stored = info["scores"]
        reference = info["controls"]
        check(info["shape"]==[24,len(starts)//2,2,2] and info["inputs"]==digest(inputs)
              and info["sha256"]==digest(casefile),"case archive binding")
        archive = np.frombuffer(gzip.decompress(casefile.read_bytes()),"<u2").reshape(24,-1,2)
    truth = np.zeros_like(events)
    check(len(stored)==24 and stored[0]==reference,"missing results")
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source,render = folder/"canonical.dat",folder/"symbols.dat"
        source.write_bytes(events)
        render.write_bytes(raw)
        def execute(k):
            table = programs[k]
            with TemporaryDirectory(dir=folder) as temp:
                private = Path(temp)
                model = private/"program.cpt"
                model.write_bytes(table)
                a,b = private/"trace",private/"view"
                parity.invoke([exe,model,source,a,"-"])
                parity.invoke([exe,model,render,b,lookup])
                data = np.empty((len(starts),2),dtype="<u2")
                wrong = np.empty(len(starts),np.int64)
                fingerprint = sha256()
                with a.open("rb") as f,b.open("rb") as g:
                    for i in range(0,len(starts),CHUNK):
                        j = min(i+CHUNK,len(starts))
                        lo,hi = starts[i]-1,ends[j-1]
                        block = f.read(2*(hi-lo))
                        check(block==g.read(len(block)),f"{name}/{k}/{i} R1 mismatch")
                        if k==0:
                            # The independent product guarantees identity on all inputs.
                            truth[lo:hi] = np.frombuffer(block,np.uint8)[1::2]
                        data[i:j],wrong[i:j] = direct(table,block,events[lo:hi],
                                                        starts[i:j]-lo,ends[i:j]-lo,truth[lo:hi])
                        fingerprint.update(block)
                    check(not (f.read(1) or g.read(1)),"trailing native bytes")
                if archive is not None:
                    check(np.array_equal(data,archive[k]),f"{name}/{k} first errors or labels")
                totals = summarize(data,wrong,ends-starts,truth[ends-1],columns,n)
                check(totals==stored[k],f"{name}/{k} independent counts")
                record = dict(trace=fingerprint.hexdigest(),cases=sha256(data).hexdigest())
                if resume:
                    cut = min(64,len(ends)-1)
                    split_at = int((starts[cut]+ends[cut])//2)
                    stop = int(ends[min(cut+1,len(ends)-1)])
                    record["resumed"] = restart(exe,private,table,events[:stop],raw[:stop],lookup,split_at)
                return record
        first = execute(0)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = [first,*pool.map(execute,range(1,24))]
    return dict(groups=len(ends)//2,ticks=len(events)-len(ends),steps=len(events),
                data=digest(inputs),tables=results),stored

def verify(run,native,workers):
    cfg,ids,_ = registration(run)
    dev = read(run/"start.json")["mode"]=="development"
    build,exe,lookup,permutation = native_frontier.verify_build(native)
    blob = (run/"tables.bin").read_bytes()
    tables = [blob[i:i+476] for i in range(0,len(blob),476)]
    check(product(decode(tables[0]))[1]==[] and product(decode(
          (run/"reference.cpt").read_bytes()))[1]==[],"reference product mismatch")
    report = {}
    suffix = "development" if dev else "validation"
    spec = (suffix,("id","unknown"),cfg[suffix]["n"])
    report[suffix],_ = check_block(run,spec,tables,exe,lookup,permutation,workers,True)
    scores = [{} for _ in tables]
    for spec in shard_names(dev):
        name = spec[0]
        report[name],counts = check_block(run,spec,tables,exe,lookup,permutation,workers,
                                          resume=name in ("pilot-dispatch","dispatch-0"))
        for total,block in zip(scores,counts,strict=True):
            for family,row in block.items():
                t = total.setdefault(family,{})
                for metric,k in row.items():
                    t[metric] = t.get(metric,0)+k
        print("C99 checked",name,report[name]["groups"],"pairs",flush=True)
    check(scores==read(run/"scores.json.gz") and scores[0]==read(run/"controls.json"),
          "wrong aggregate score")
    totals = read(run/"inputs.json")
    ticks = sum(row["ticks"] for name,row in report.items() if name!=suffix)
    check(ticks==totals["ticks"],"wrong tick count")
    return dict(format="counterpoint-sentinel-native-v11",target=build["compiler"]["target"],
                receipt=digest(run/"receipt.json"),binary=digest(exe),lookup=digest(lookup),
                checker=digest(Path(__file__)),build=digest(native/"parity.json"),
                ids=digest(run/"ids.bin"),programs=24,assignments=int(ids.size),
                budgets=list(BUDGETS),arms=list(ARMS),panels=list(COMMON),
                views=["canonical","R1"],traces=report,validation_pairs=report[suffix]["groups"],
                pairs=totals["groups"],ticks=ticks,compared_steps=48*sum(x["steps"] for x in report.values()),
                evaluation_steps=48*(ticks+totals["episodes"]),fresh_process_resumes=48)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("run","native","out"):
        parser.add_argument("--"+key,required=True,type=Path)
    parser.add_argument("--workers",type=int,choices=(1,2),default=1)
    args = parser.parse_args()
    check(not args.out.resolve().is_relative_to(args.native.resolve()),"choose output outside build")
    started = perf_counter()
    record = verify(args.run.resolve(),args.native.resolve(),args.workers)
    save_audit(args.out,args.run,record)
    print(record["target"],record["compared_steps"],"state/action pairs checked in",
          round(perf_counter()-started,2),"s")
