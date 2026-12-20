"""V11 local campaign. Freeze before acquiring any private trial or test job."""
from hashlib import sha256
from pathlib import Path
import platform
from time import perf_counter

import numpy as np

from balance import campaign as previous
from challenge import domain
from counterpoint.export import encode,decode
from counterpoint.io import ROOT,digest,index,read,save,utc
from frontier.campaign import bind,check,require
from . import cohort,practice,replay,scoring,stats,storage,survey,training

CONFIG = ROOT/"configs/sentinel-v11.json"
FREEZE = ROOT/"configs/freeze-v11.json"


def sources():
    extra = [CONFIG,replay.POLICY,ROOT/"PROTOCOL-v11.md",ROOT/"docs/v11-cohort.md",
             ROOT/"tools/train_sentinel.py",ROOT/"runs/v10/receipt.json",
             *sorted((ROOT/"sentinel").glob("*.py"))]
    return {**previous.sources(),**{p.relative_to(ROOT).as_posix():digest(p) for p in extra}}


def settings(development):
    cfg = read(CONFIG)
    first = cfg["development_first" if development else "first_seed"]
    count = cfg["development_seeds" if development else "training_seeds"]
    cfg["seeds"] = list(range(first,first+count))
    require({p:d["common"] for p,d in cfg["panels"].items()}==replay.COMMON and
            all(d["arms"]==list(replay.ARMS) for d in cfg["panels"].values()),"wrong arms")
    require(len(set(cohort.CELLS))==len(cohort.CELLS) and
            sorted(cfg["budgets"])==[1,2,4,8] and cfg["focal"]==[1,2],"invalid design")
    if development:
        cfg["bootstrap"] = 128
    return cfg


def freeze(dev):
    check(dev)
    header = read(dev/"start.json")
    files = sources()
    require(header["mode"]=="development" and header["files"]==files
            and header["config"]==settings(True),"stale development run")
    if FREEZE.exists():
        require(read(FREEZE)["files"]==files,"use a new registration")
        return
    save(FREEZE,dict(time=utc(),files=files,development=digest(dev/"receipt.json")))


def public_history():
    history = storage.HistoryIndex()
    history.previous()
    labels,sig,actions = survey.setup(training.answer)
    table = survey.programs(sig,actions)[0]
    require(replay.policy()["anchors"]==sha256(labels).hexdigest(),"unexpected setup")
    history.rehearsal(w for pair in replay.v10.practice.practice(table) for w in pair)
    def histories():
        digest = sha256()
        for i in range(practice.BLOCKS):
            for pair in practice.practice(table,practice.SIZE,practice.KEY+i):
                for w in pair:
                    digest.update(bytes([len(w)])+w)
                    yield w
        require(digest.hexdigest()==replay.policy()["practice"]["sha256"],"changed practice")
    history.rehearsal(histories())
    return history


def execute(out,development=False,verify=False):
    started = perf_counter()
    out = Path(out)
    header = out/"start.json"
    if verify:
        check(out)
        development = read(header)["mode"]=="development"
    mode = "development" if development else "locked"
    cfg,files = settings(development),sources()
    if not development:
        require(read(FREEZE)["files"]==files,"frozen source changed")
    if header.exists():
        old = read(header)
        require((old["config"],old["mode"],old["files"])==(cfg,mode,files),"campaign mismatch")
        if not verify and (out/"receipt.json").exists():
            check(out)
            print("Already sealed. No new acquisition.")
            return
    else:
        require(not verify and (not out.exists() or not any(out.iterdir())),"need fresh output")
        save(header,dict(mode=mode,config=cfg,files=files,started=utc(),numpy=np.__version__,
                         python=platform.python_version(),platform=platform.platform()))
    storage.match(out/"reference.cpt",encode(domain.table()),verify)
    ids,registry,latest = training.acquire(out,cfg,verify)
    print("Rebuilding disjointness index",flush=True)
    history = public_history()
    if not development:
        storage.exclude_pilot(cfg,history)
    spec = cfg["development" if development else "validation"]
    name = "development" if development else "validation"
    validation,_ = storage.obtain(out,(name,None,spec["key"],spec["n"]),verify,history)
    counts,_,_ = scoring.score_chunk(validation,list(map(decode,registry)))
    winners = training.validate(out,cfg,counts,ids,latest,verify)
    print("Bound validation and checkpoints",flush=True)
    outcomes,scores,proofs = scoring.evaluate(out,cfg,registry,history,development,verify)
    del history
    print("All input checks passed. Starting paired inference",flush=True)
    for suite,comparisons,decisions in stats.comparisons(cfg,ids,scores,proofs,outcomes,winners):
        storage.bundle(out/(suite+"-contrast.json.gz"),comparisons,verify)
        bind(out/(suite+"-decision.json"),decisions,verify)
        print(suite,{p:decisions[p]["consistent"] for p in ("pulse","blackout")},flush=True)
    require(files==sources(),"source changed during campaign")
    if not verify:
        save(out/"receipt.json",dict(finished=utc(),seconds=perf_counter()-started,sha256=index(out)))
    check(out)
    print("Verified" if verify else "Sealed",mode,"in",round(perf_counter()-started,2),"seconds")
