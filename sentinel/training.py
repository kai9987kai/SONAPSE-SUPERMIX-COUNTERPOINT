"""Aligned training and per-seed transcripts. Private wirings exist only in the harness."""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
from time import perf_counter

import numpy as np

from balance.campaign import answer,bindings as previous
from challenge import learn
from counterpoint.export import encode
from counterpoint.io import digest,packed,save,read,unpack,write,utc
from frontier.campaign import require
from horizon.campaign import translate
from . import replay,storage,survey


def bindings(seed,panel):
    return previous(seed,replay.EXTRA.get(panel,panel))


def audit_panel(log, seed, cfg, name):
    spec = cfg["panels"][name]
    tree,base = replay.schedule(seed,name)
    key = bindings(seed,name)
    require(log["layout"]==replay.layout(seed,name), "wrong layout")
    def replies(path):
        return [[list(learn.probe_word((s,e),j)),answer(learn.probe_word((s,key[e]),j))]
                for s,e,j in path]
    shared = [p+q for p in learn.ACCESS for q in (*learn.PROBES,(11,))]
    expected = [[list(w),answer(w)] for w in shared]+replies(base)
    require(len(expected)==spec["common"] and log["common"]==expected, "invalid base transcript")
    require(list(log["arms"])==spec["arms"] and log["bindings"]==key,"panel mismatch")
    eligible = {(s,e,j) for s,e in learn.EDGES for j in range(3)
                if (s,e) not in tree and (s,e,j) not in base}
    costs = {str(b):{} for b in cfg["budgets"]}
    menus = replay.windows(seed,name)
    offered = {}
    for window in menus:
        if id(window) not in offered:
            offered[id(window)] = frozenset(window)
    windows = [offered[id(w)] for w in menus]
    for arm,record in log["arms"].items():
        path = list(map(tuple,record["order"]))
        require(len(path)==len(set(path))==2*max(cfg["budgets"]) and set(path)<=eligible,
                "invalid paid coordinate")
        require(all(q in window for q,window in zip(path,windows)),"outside window")
        require(record["labels"]==replies(path),"incorrect replies")
        counts = record["remaining"]
        require(len(counts)==len(path)+1 and counts==sorted(counts,reverse=True)
                and min(counts)>0,"invalid version space")
        for b in cfg["budgets"]:
            calls = [tuple(w) for w,_ in expected+record["labels"][:2*b]]
            costs[str(b)][arm] = dict(labels=len(calls),unique=len(set(calls)),ticks=sum(map(len,calls)))
    return costs


@lru_cache(1)
def tables():
    labels,sig,actions = survey.setup(answer)
    require(sha256(labels).hexdigest()==replay.policy()["anchors"],"different trusted setup")
    registry = {encode(rows):i for i,rows in enumerate(survey.programs(sig,actions))}
    require(len(registry)==24,"unexpected program aliases")
    return registry


@lru_cache(1024)
def normalize(rows,key):
    return encode(translate([list(row) for row in rows],key))


def record(out,seed):
    return out/"seeds"/f"{seed}.json.gz"


def train(job):
    out,seed,cfg,verify = job
    path = record(out,seed)
    panels = cfg["panels"]
    if path.exists() or verify:
        saved = unpack(path)
        require(saved["seed"]==seed,"bad seed checkpoint")
        if not verify:
            return
        original = saved["logs"]
    started = perf_counter()
    logs,costs,blocks = {},{},[]
    encoded = tables()
    for name,panel in panels.items():
        if verify:
            transcript = original[name]
            queries = iter(transcript["common"]+[p for a in panel["arms"]
                                                 for p in transcript["arms"][a]["labels"]])
            def recorded(word):
                question,y = next(queries)
                require(list(word)==question,"changed question order")
                return y
        key = bindings(seed,name)
        def device(coord):
            s,e,j = coord
            if verify:
                return recorded(learn.probe_word((s,e),j))
            return answer(learn.probe_word((s,key[e]),j))
        learned,log = replay.fit(recorded if verify else answer,device,seed,cfg["budgets"],name)
        log["bindings"] = key
        for budget in cfg["budgets"]:
            for arm in panel["arms"]:
                table = learned[budget][arm]
                raw = normalize(tuple(map(tuple,table)),tuple(key))
                require(len(raw)==476<=cfg["gate"]["bytes"],"controller size")
                blocks.append(encoded[raw])
        if verify:
            require(next(queries,None) is None and log==original[name],"replay mismatch")
        costs[name] = audit_panel(log,seed,cfg,name)
        logs[name] = log
    require(logs["scan"]["common"]==logs["open"]["common"]==logs["static"]["common"]
            and logs["burst"]["common"]==logs["shuffled"]["common"],"shared screen mismatch")
    require(all(logs[name]["common"]==logs["cold"]["common"] for name in replay.STRUCTURED),
            "different trusted anchors")
    require(logs["stress"]["bindings"]==logs["cold"]["bindings"], "stress control changed")
    for panel,base in replay.SCHEDULED.items():
        require(logs[panel]["bindings"]==logs[base]["bindings"] and
                logs[panel]["layout"]==logs[base]["layout"],"unmatched device")
    require(all(set(log["arms"])==set(replay.ARMS) for log in logs.values()),"missing method")
    raw = bytes(blocks).hex()
    if verify:
        require(saved["costs"]==costs and saved["ids"]==raw,"checkpoint mismatch")
        return
    body = dict(seed=seed,time=utc(),seconds=perf_counter()-started,logs=logs,costs=costs,ids=raw)
    write(path,packed(body))


def acquire(out,cfg,verify):
    registry = list(tables())
    storage.match(out/"tables.bin",b"".join(registry),verify)
    spec = {k:cfg[k] for k in ("panels","budgets","gate")}
    jobs = ((out,s,spec,verify) for s in cfg["seeds"])
    with ProcessPoolExecutor(max_workers=cfg["workers"]) as pool:
        for n,_ in enumerate(pool.map(train,jobs,chunksize=4),1):
            if n%128==0 or n==len(cfg["seeds"]):
                print(f"Checked {n}/{len(cfg['seeds'])} training seeds",flush=True)
    stamps = {}
    rows = []
    latest = ""
    seconds = 0.
    for seed in cfg["seeds"]:
        path = record(out,seed)
        item = unpack(path)
        stamps[str(seed)] = digest(path)
        latest = max(latest,item["time"])
        seconds += item["seconds"]
        rows.append(bytes.fromhex(item["ids"]))
    ids = np.frombuffer(b"".join(rows),np.uint8).reshape(
        len(rows),len(cfg["panels"]),len(cfg["budgets"]),len(replay.ARMS))
    require(ids.max()<len(registry),"invalid controller ID")
    storage.match(out/"ids.bin",ids.tobytes(),verify)
    receipt = dict(checkpoints=stamps,latest=latest,seconds=seconds,
                   programs=digest(out/"tables.bin"),ids=digest(out/"ids.bin"),shape=list(ids.shape))
    storage.bundle(out/"training.json.gz",receipt,verify)
    return ids,registry,latest


def validate(out,cfg,scores,ids,latest,verify):
    """Register the validation winner before obtaining any test input."""
    method = cfg["budgets"].index(cfg["primary"])
    choices = {}
    counts = np.array([[sum(s[c][key] for c in ("id","unknown"))
                        for key in ("complete","successes","groups")] for s in scores],np.int64)
    for i,name in enumerate(cfg["panels"]):
        values = {}
        for j,arm in enumerate(replay.ARMS):
            a,b,n = counts[ids[:,i,method,j]].sum(axis=0)
            values[arm] = [float(a/n),float(b/n)]
        winners = {candidate:max((a for a in values if a!=candidate),key=values.get)
                   for candidate in ("targeted","standard")}
        choices[name] = dict(validation=values,winner=winners)
    payload = dict(training=digest(out/"training.json.gz"),scores=scores,choices=choices)
    path = out/"selection.json"
    marker = out/"acquisition.json"
    if not verify and not path.exists():
        require(not marker.exists() and not any((out/"inputs").glob("prior-*")),"premature test")
        save(path,dict(time=utc(),**payload))
    data = read(path)
    require(data==dict(time=data["time"],**payload) and latest<=data["time"],"selection mismatch")
    if not verify and not marker.exists():
        require(not any((out/"inputs").glob("prior-*")),"missing acquisition marker")
        save(marker,dict(time=utc(),selection=digest(path)))
    receipt = read(marker)
    require(receipt["time"]>=data["time"] and receipt["selection"]==digest(path),"acquisition mismatch")
    return {k:v["winner"] for k,v in choices.items()}
