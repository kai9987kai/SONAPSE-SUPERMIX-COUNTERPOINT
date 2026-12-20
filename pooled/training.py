"""Compact, deterministic, restartable answer and deployment records."""
from concurrent.futures import ProcessPoolExecutor
import gzip
from pathlib import Path
from time import perf_counter

import numpy as np

from challenge.learn import ACCESS,PROBES,probe_word
from counterpoint.io import digest,save,read,write
from frontier.campaign import require,bind
from sentinel import replay as prior
from sentinel.training import answer,bindings,tables,normalize
from . import replay

PANELS = replay.PANELS
ARMS = ("pooled","targeted","standard","guarded","local","mean","balanced")
BLOCK = 256
# Per buyer 4 x (state,command,query,answer,remaining_lo,remaining_hi)
# followed by two deployment IDs. All rows share fixed trusted setup words.
WIDTH = 26
ANCHORS = tuple(p+q for p in ACCESS for q in (*PROBES,(11,)))
SETUP = tuple((list(w),answer(w)) for w in ANCHORS)


def record(seed):
    raw = bytearray()
    catalogue = tables()
    for panel in PANELS:
        key = tuple(bindings(seed,panel))
        def device(query):
            s,e,j = query
            return answer(probe_word((s,key[e]),j))
        # Each logical buyer pays for the same fixed setup and its own four answers.
        new,log = replay.fit(answer,device,seed,(1,2),panel,trusted_layout=True)
        earlier,logs = prior.fit(answer,device,seed,(1,2),panel,ARMS[1:])
        require(logs["common"]==[[w,y] for w,y in SETUP] and
                log["setup"]==[y for _,y in SETUP] and log["layout"]==logs["layout"],"different setup")
        for arm in ARMS:
            data = log if arm=="pooled" else logs["arms"][arm]
            require(len(data["order"])==4 and len(set(map(tuple,data["order"])))==4 and
                    data["remaining"][0]==840 and len(data["remaining"])==5,"incorrect budget")
            for k,((s,e,j),(word,y)) in enumerate(zip(data["order"],data["labels"],strict=True)):
                require(word==list(probe_word((s,e),j)) and 0<data["remaining"][k+1]<=data["remaining"][k],
                        "bad transcript")
                raw.extend([s,e,j,y])
                raw.extend(data["remaining"][k+1].to_bytes(2,"little"))
            for b in (1,2):
                table = new[b] if arm=="pooled" else earlier[b][arm]
                blob = normalize(tuple(map(tuple,table)),key)
                raw.append(catalogue[blob])
    require(len(raw)==len(PANELS)*len(ARMS)*WIDTH,"record width")
    return bytes(raw)


def blocks(cfg):
    start,n = cfg["first"],cfg["seeds"]
    require(n%BLOCK==0,"unequal seed blocks")
    return list(range(start,start+n,BLOCK))


def checkpoint(run,start):
    return run/"answers"/(str(start)+".bin.gz")


def generate(start):
    return start,b"".join(record(seed) for seed in range(start,start+BLOCK))


def decode(data):
    rows = np.frombuffer(data,np.uint8).reshape(BLOCK,len(PANELS),len(ARMS),WIDTH)
    return rows,rows[:,:,:,24:].transpose(0,1,3,2)


def match(path,value,verify):
    if path.exists() or verify:
        require(path.read_bytes()==value,"different file "+str(path))
    else:
        write(path,value)


def acquire(run,cfg,workers,verify=False):
    start_time = perf_counter()
    match(run/"tables.bin",b"".join(tables()),verify)
    bind(run/"setup.json",[[w,y] for w,y in SETUP],verify)
    schedule = blocks(cfg)
    pending = [s for s in schedule if verify or not checkpoint(run,s).exists()]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,(s,raw) in enumerate(pool.map(generate,pending)):
            path = checkpoint(run,s)
            if verify:
                require(gzip.decompress(path.read_bytes())==raw,"changed seed block")
            else:
                write(path,gzip.compress(raw,compresslevel=5,mtime=0))
            if i%4==0 or i+1==len(pending):
                print("Replayed" if verify else "Acquired",(len(schedule)-len(pending)+i+1)*BLOCK,
                      "of",cfg["seeds"],"seeds",round(perf_counter()-start_time,1),"s",flush=True)
    ids = []
    costs = np.zeros((len(PANELS),2,len(ARMS)),np.int64)
    setup_ticks = sum(len(w) for w,y in SETUP)
    sizes = np.array([[[len(probe_word((s,e),j)) for j in range(3)] for e in range(9)]
                      for s in range(18)],np.int64)
    checksums = {}
    for s in schedule:
        path = checkpoint(run,s)
        rows,programs = decode(gzip.decompress(path.read_bytes()))
        checksums[str(s)] = digest(path)
        require(programs.max()<24,"unknown program")
        ids.append(programs)
        probes = rows[:,:,:,:24].reshape(BLOCK,len(PANELS),len(ARMS),4,6)
        ticks = sizes[probes[...,0],probes[...,1],probes[...,2]]
        for j in (0,1):
            costs[:,j,:] += ticks[:,:,:,:2*(1+j)].sum(axis=(0,3))+BLOCK*setup_ticks
    ids = np.concatenate(ids)
    for arm in ("targeted","pooled","standard","mean"):
        for peer in ("local","guarded"):
            require(((ids[:,:,:,ARMS.index(peer)]!=0)|(ids[:,:,:,ARMS.index(arm)]==0)).all(),
                    "lost exact recovery")
    match(run/"ids.bin",ids.tobytes(),verify)
    record = dict(seeds=cfg["seeds"],block=BLOCK,width=WIDTH,assignments=int(ids.size),
                  arms=list(ARMS),panels=list(PANELS),labels=[74,76],ticks=costs.tolist(),
                  shape=list(ids.shape),paid_answers=int(ids.size*2),blocks=checksums,
                  tables=digest(run/"tables.bin"),setup=digest(run/"setup.json"),ids=digest(run/"ids.bin"))
    bind(run/"training.json",record,verify)
    return ids
