"""Fresh job pairs evaluated twice, changing only the two inspection scripts."""
from hashlib import sha256

import numpy as np

from counterpoint.export import decode
from counterpoint.io import ROOT,read,digest,unpack
from frontier.campaign import require,bind
from sentinel import campaign as original,cohort,scoring,storage

SUITES = {"long":cohort.PRIMARY,"short":cohort.REPLICATION,
          "double":cohort.v10.PRIMARY,"single":cohort.v9.PRIMARY}
PAIRED = tuple(zip(cohort.INSPECTED,SUITES["double"]+SUITES["single"],strict=True))


def remove_checks(group,bare):
    before,_,x,y = cohort.split(group)
    prefix = before+[12] if before else []
    return dict(group,cell=bare,words=[prefix+x,prefix+y])


def register(history,groups,bare):
    # A short unchecked job is its own terminal job and is indexed only once.
    history.register(groups)
    if bare[0]["cell"] in SUITES["double"]:
        for item in bare:
            for word in item["words"]:
                history.new.extend(sha256(bytes(word)).digest())


def earlier(pilot):
    history = original.public_history()
    for name in ("v11-dev","v11"):
        run = ROOT/"runs"/name
        files = read(run/"receipt.json")["sha256"]
        for key,value in files.items():
            if key.startswith("inputs/") and key.endswith(".json.gz"):
                require(digest(run/key)==value,"previous input block changed")
                for g in storage.old_groups(run/key):
                    for word in (*g["words"],*cohort.pieces(g)):
                        history.old.extend(sha256(bytes(word)).digest())
        print("Indexed earlier inputs",name,flush=True)
    for name,off in PAIRED:
        checked = unpack(pilot/"inputs"/(name+".json.gz"))
        bare = unpack(pilot/"inputs"/(off+".json.gz"))
        register(history,checked,bare)
    history.old.extend(history.new)
    history.new.clear()
    return history


def compare(run,cfg,verify,pilot):
    raw = (run/"tables.bin").read_bytes()
    programs = [decode(raw[i:i+476]) for i in range(0,len(raw),476)]
    require(len(programs)==24,"unexpected catalogue")
    n = cfg["pairs_per_family"]
    # Only the confirmation study needs cross-version history separation.
    history = storage.HistoryIndex() if pilot is None else earlier(pilot)
    labels,reports,summaries = {},{},{}
    for cell,bare in PAIRED:
        path = run/"inputs"/(cell+".json.gz")
        checked = ([cohort.draw(cfg["key"],cell,i) for i in range(n)]
                   if verify or not path.exists() else unpack(path))
        report = cohort.audit(checked,cell,n)
        off = [remove_checks(g,bare) for g in checked]
        register(history,checked,off)
        for name,items in ((cell,checked),(bare,off)):
            dest = run/"inputs"/(name+".json.gz")
            storage.bundle(dest,items,verify)
            scores,controls,good = scoring.shard(run,(name,),items,programs,verify)
            require(controls==scores[0] and controls[name]["complete"]==n,"imperfect reference")
            labels[name] = good
            summaries[name] = [v[name] for v in scores]
            reports[name] = dict(pairs=n,ticks=sum(2*len(g["words"][0]) for g in items),
                                 inputs=digest(dest),program_masks=sha256(good.tobytes()).hexdigest())
        require(not (labels[cell] & ~labels[bare]).any(),"checking improved an already incorrect job")
        reports[cell]["inspection"] = report
        print("Paired jobs",cell,bare,n,flush=True)
    proof = history.check()
    require(proof["fresh_distinct"]==44*n,"history count")
    bind(run/"jobs.json",dict(paired_jobs=8*n,scored_variants=16*n,history=proof,blocks=reports),verify)
    storage.bundle(run/"scores.json.gz",summaries,verify)
    return labels


def patterns(labels,checked,bare):
    """Keep both outcomes together when resampling each underlying job."""
    merged = labels[checked].astype(np.uint64)+(labels[bare].astype(np.uint64)<<24)
    masks,counts = np.unique(merged,return_counts=True)
    values = ((masks[:,None]>>np.arange(48,dtype=np.uint64))&1).astype(np.int64)
    require(values[:,0].all() and values[:,24].all() and
            (values[:,:24]<=values[:,24:]).all(),"invalid pairing")
    return values,counts
