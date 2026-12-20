"""Measure standalone acquisition cost on the registered development transcripts.

Timing never affects policy selection. One fresh process per method. Import,
transcript loading and CPT1 comparison are outside the timed region. Replaying
a terminal answer from a list removes hardware I/O from the measurement.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter_ns, process_time_ns

import numpy as np

from balance import replay
from balance.campaign import translate
from counterpoint.export import encode
from counterpoint.io import ROOT, digest, read, save, unpack

DEV = ROOT/"runs/v10-dev"
METHODS = ("local","guarded","targeted")
PANELS = ("pulse","blackout")


def measure(log,seed,panel,arm,budget,expected):
    common,paid = log["common"],log["arms"][arm]
    setup = iter(common)
    transcript = iter(zip(paid["order"],paid["labels"],strict=True))

    def anchor(word):
        actual,y = next(setup)
        if list(word)!=actual:
            raise ValueError("wrong setup input")
        return y

    def device(coord):
        actual,(_,y) = next(transcript)
        if list(coord)!=actual:
            raise ValueError("wrong purchase")
        return y

    c = process_time_ns()
    t = perf_counter_ns()
    models,record = replay.fit(anchor,device,seed,[budget],panel,[arm])
    elapsed = perf_counter_ns()-t
    cpu = process_time_ns()-c
    if record["common"]!=common or tuple(record["arms"])!=(arm,):
        raise ValueError("wrong arm or common labels")
    m = 2*budget
    for k in ("order","labels","remaining"):
        if record["arms"][arm][k]!=paid[k][:m+int(k=="remaining")]:
            raise ValueError("standalone purchase mismatch")
    raw = encode(translate(models[budget][arm],log["bindings"]))
    if len(raw)!=476 or raw!=expected:
        raise ValueError("deployment mismatch")
    return elapsed,cpu


def peak_bytes():
    # Optional on Windows. This is the whole process peak including the
    # interpreter, imports and development fixture, never deployment memory.
    try:
        import psutil
    except ImportError:
        return None
    return getattr(psutil.Process().memory_info(),"peak_wset",None)


def worker(arm):
    header = read(DEV/"start.json")
    if header["mode"]!="development":
        raise ValueError("development timings only")
    receipt = read(DEV/"receipt.json")["sha256"]
    for name in ("ids.json","start.json","tables.bin"):
        if digest(DEV/name)!=receipt[name]:
            raise ValueError("damaged development data")
    ids,tables = read(DEV/"ids.json"),(DEV/"tables.bin").read_bytes()
    seeds = header["config"]["seeds"]
    if len(seeds)<2:
        raise ValueError("need cold and warm calls")
    timed = {(p,b):[] for p in PANELS for b in (1,2)}
    h = sha256()
    calls = []
    for i,s in enumerate(seeds):
        path = DEV/str(s)/"labels.json.gz"
        if digest(path)!=receipt[str(s)+"/labels.json.gz"]:
            raise ValueError("damaged development transcript")
        logs = unpack(path)
        # The same cold call for all policies, then a rotation so each of
        # the four requests is first on 63 or 64 of the remaining devices.
        order = list(timed)
        k = i%len(order)
        for p,b in (order[k:]+order[:k]) if i else [order[0]]:
            idx = ids[p][str(s)][str(b)][arm]
            expected = tables[476*idx:476*(idx+1)]
            elapsed,cpu = measure(logs[p],s,p,arm,b,expected)
            h.update(expected)
            if i:
                timed[p,b].append((elapsed,cpu))
            else:
                cold = dict(panel=p,budget=b,seed=s,ms=elapsed/1e6,cpu_ms=cpu/1e6)
            calls.append([s,p,b,elapsed,cpu])
    warm = []
    for (p,b),times in timed.items():
        wall,cpu = np.asarray(times).T
        p50,p95 = np.percentile(wall/1e6,[50,95])
        warm.append(dict(panel=p,budget=b,calls=len(times),p50_ms=float(p50),p95_ms=float(p95),
                         wall_ms=int(wall.sum())/1e6,cpu_ms=int(cpu.sum())/1e6))
    return dict(cold=cold,warm=warm,working_set_peak_bytes=peak_bytes(),
                cpt1_sequence_sha256=h.hexdigest(),samples=calls)


def benchmark():
    result = dict(development_sha256=digest(DEV/"receipt.json"),python=platform.python_version(),
                  os=platform.platform(),machine=platform.machine(),processor=platform.processor(),
                  numpy=np.__version__,columns=["seed","panel","budget","elapsed_ns","cpu_ns"],
                  methods={})
    for arm in METHODS:
        raw = subprocess.check_output([sys.executable,"-B","-m","tools.balance_cost","--worker",arm],
                                      cwd=ROOT)
        d = json.loads(raw)
        result["methods"][arm] = d
        print(arm,len(d["samples"]),"matches",round(d["cold"]["ms"],2),"ms first call",
              [round(r["p50_ms"],2) for r in d["warm"]],"ms warm medians",flush=True)
    return result


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=ROOT/"build/v10-cost.json")
    parser.add_argument("--worker",choices=METHODS,help="measure one policy in a fresh process")
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.worker)))
    else:
        if args.out.resolve().is_relative_to(ROOT/"runs") or args.out.suffix!=".json":
            parser.error("use a JSON file outside campaign archives")
        save(args.out,benchmark())
