"""Register a secondary test once. Keep every result and each paid branch."""
from pathlib import Path
from time import perf_counter
import platform

import numpy as np

from counterpoint.io import ROOT,digest,index,read,save,utc
from frontier.campaign import bind,check,require
from sentinel.campaign import sources as prior
from . import jobs,replay,stats,training

CONFIG = ROOT/"configs/pooled.json"
FREEZE = ROOT/"configs/freeze-pooled.json"
PILOT = ROOT/"runs/pooled-dev"


def sources():
    paths = [CONFIG,replay.POLICY,ROOT/"PROTOCOL-pooled.md",ROOT/"configs/freeze-v11.json",
             ROOT/"runs/v11/receipt.json",ROOT/"runs/v11-dev/receipt.json",
             ROOT/"prepared_replay.py",ROOT/"prepared_sentinel.py",ROOT/"tools/report_sentinel.py",
             ROOT/"tools/audit_sentinel.py",*sorted((ROOT/"pooled").glob("*.py"))]
    previous = prior()
    require(read(ROOT/"configs/freeze-v11.json")["files"]==previous,"changed registered V11 source")
    return {**previous,**{p.relative_to(ROOT).as_posix():digest(p) for p in paths}}


def settings(dev):
    doc = read(CONFIG)
    require(tuple(doc["panels"])==training.PANELS and tuple(doc["arms"])==training.ARMS and
            doc["budgets"]==[1,2] and doc["setup"]==72 and doc["answers_per_replay"]==2 and
            doc["controller_bytes"]==476,"wrong design")
    return doc["development" if dev else "locked"]


def freeze():
    check(PILOT)
    start = read(PILOT/"start.json")
    files = sources()
    require(start["mode"]=="development" and start["files"]==files and
            start["config"]==settings(True),"wrong pilot")
    if FREEZE.exists():
        require(read(FREEZE)["files"]==files and read(FREEZE)["pilot"]==digest(PILOT/"receipt.json"),
                "different freeze")
    else:
        save(FREEZE,dict(time=utc(),pilot=digest(PILOT/"receipt.json"),files=files))


def run(folder,dev,workers,verify=False):
    started = perf_counter()
    if verify:
        check(folder)
        dev = read(folder/"start.json")["mode"]=="development"
    mode = "development" if dev else "locked"
    cfg,files = settings(dev),sources()
    if not dev:
        require(read(FREEZE)["files"]==files and read(FREEZE)["pilot"]==digest(PILOT/"receipt.json"),
                "freeze mismatch")
        check(PILOT)
    header = folder/"start.json"
    if header.exists():
        start = read(header)
        require((start["mode"],start["config"],start["files"])==(mode,cfg,files),"changed run")
        if (folder/"receipt.json").exists() and not verify:
            check(folder)
            print("Already sealed")
            return
    else:
        require(not verify and (not folder.exists() or not any(folder.iterdir())),"choose a fresh folder")
        start = dict(mode=mode,config=cfg,files=files,time=utc(),python=platform.python_version(),
                     numpy=np.__version__,platform=platform.platform(),workers=workers)
        save(header,start)
    if not dev:
        require(read(FREEZE)["time"]<=start["time"],"study predates freeze")
    ids = training.acquire(folder,cfg,workers,verify)
    pin = folder/"acquisition.json"
    if not pin.exists():
        require(not verify and not (folder/"inputs").exists(),"unbound test inputs")
        save(pin,dict(time=utc(),training=digest(folder/"training.json")))
    receipt = read(pin)
    require(receipt["training"]==digest(folder/"training.json") and receipt["time"]>=start["time"],
            "changed assignment")
    print("All deployments bound before job generation",flush=True)
    labels = jobs.compare(folder,cfg,verify,None if dev else PILOT)
    print("All matched jobs and checks complete",flush=True)
    result = stats.analyze(cfg,ids,labels)
    bind(folder/"results.json",result,verify)
    summary = stats.decisions(result)
    bind(folder/"decisions.json",summary,verify)
    require(files==sources(),"source changed during campaign")
    if not verify:
        save(folder/"receipt.json",dict(finished=utc(),seconds=perf_counter()-started,sha256=index(folder)))
    check(folder)
    require(read(folder/"receipt.json")["finished"]>=receipt["time"],"wrong chronology")
    print(summary)
    print("Verified" if verify else "Sealed",mode,round(perf_counter()-started,1),"s")
