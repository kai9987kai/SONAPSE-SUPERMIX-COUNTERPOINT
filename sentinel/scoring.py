"""Stream full traces and compress identical program-by-pair outcomes losslessly."""
from concurrent.futures import ThreadPoolExecutor
import gzip

import numpy as np

from challenge import domain
from counterpoint.export import decode
from counterpoint.io import read,write,digest
from frontier.campaign import bind,require
from tools.verify_v2 import product
from .batch import Batch
from . import storage,cohort

CLEAN = 65535


def merge(results,source):
    for cell,row in source.items():
        current = results.setdefault(cell,{})
        for name,count in row.items():
            current[name] = current.get(name,0)+int(count)


def score_chunk(rows,programs,workers=3):
    """Return all ticks' summary, terminal decisions and uint16 first offsets."""
    controls = {}
    totals = [{} for _ in programs]
    cases = np.empty((len(programs),len(rows),2,2),dtype="<u2")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for begin in range(0,len(rows),4096):
            part = rows[begin:begin+4096]
            batch = Batch(part)
            truth = batch.score(domain.table())[0]
            require(all(x["complete"]==x["groups"] for x in truth.values()),"bad reference")
            merge(controls,truth)
            for k,(summary,hist) in enumerate(pool.map(batch.score,programs)):
                merge(totals[k],summary)
                cases[k,begin:begin+len(part)] = hist
    return totals,controls,cases


def masks(cases):
    good = (cases[...,1]==CLEAN).all(axis=2)
    if not 1<=len(good)<=32:
        raise ValueError("expected one to 32 distinct tables")
    return np.left_shift(
        good.astype(np.uint32),np.arange(len(good),dtype=np.uint32)[:,None]).sum(0,dtype=np.uint32)


def unpack_masks(values,num):
    return ((values[:,None]>>np.arange(num,dtype=np.uint32)) & 1).astype(np.int64)


def shard(out,spec,groups,programs,verify):
    name = spec[0]
    path = out/"cases"/(name+".bin.gz")
    info = path.with_suffix(".json")
    if not verify and info.exists():
        old = read(info)
        require(old["sha256"]==digest(path),"changed case file")
        require(old["inputs"]==digest(out/"inputs"/(name+".json.gz")),"changed case input")
        raw = gzip.decompress(path.read_bytes())
        cases = np.frombuffer(raw,"<u2").reshape(len(programs),len(groups),2,2)
        return old["scores"],old["controls"],masks(cases)
    totals,controls,cases = score_chunk(groups,programs)
    raw = cases.tobytes()
    if verify or path.exists():
        require(gzip.decompress(path.read_bytes())==raw,"changed archived case")
    else:
        write(path,gzip.compress(raw,compresslevel=3,mtime=0))
    bind(info,dict(sha256=digest(path),inputs=digest(out/"inputs"/(name+".json.gz")),
                   scores=totals,controls=controls,shape=list(cases.shape)),verify)
    return totals,controls,masks(cases)


def evaluate(out,cfg,registry,history,development,verify):
    programs = list(map(decode,registry))
    evidence = []
    for program in programs:
        visited,witness = product(program)
        evidence.append(dict(visited=visited,witness=witness))
    bind(out/"products.json",evidence,verify)
    scores = [{} for _ in programs]
    baseline = {}
    bits = {}
    inputs = {}
    for spec in storage.names(cfg,development):
        groups,audit = storage.obtain(out,spec,verify,history)
        counts,control,encoded = shard(out,spec,groups,programs,verify)
        inputs[spec[0]] = {k:v for k,v in audit.items() if k!="balance"}
        for i,summary in enumerate(counts):
            merge(scores[i],summary)
        merge(baseline,control)
        cursor = 0
        # JSON key order on a resumed shard can differ from the observed order.
        for c in dict.fromkeys(g["cell"] for g in groups):
            n = control[c]["groups"]
            require(all(g["cell"]==c for g in groups[cursor:cursor+n]),"case order mismatch")
            bits.setdefault(c,[]).append(encoded[cursor:cursor+n])
            cursor += n
        require(cursor==len(groups),"missing case")
        print("Scored",spec[0],len(groups),"pairs",flush=True)
        del groups
    require(set(bits)==set(cohort.CELLS),
            "missing family")
    outcomes = {c:np.concatenate(blocks) for c,blocks in bits.items()}
    for c,vector in outcomes.items():
        frequency = unpack_masks(vector,len(scores)).sum(0)
        require(frequency.tolist()==[s[c]["complete"] for s in scores],"unmatched case count")
    counts = {k:v["groups"] for k,v in baseline.items()}
    report = dict(groups=sum(counts.values()),episodes=2*sum(counts.values()),
                  ticks=sum(row["ticks"] for row in baseline.values()),counts=counts,
                  distinct=history.check(),blocks=inputs)
    bind(out/"inputs.json",report,verify)
    storage.bundle(out/"scores.json.gz",scores,verify)
    bind(out/"controls.json",baseline,verify)
    return outcomes,scores,evidence
