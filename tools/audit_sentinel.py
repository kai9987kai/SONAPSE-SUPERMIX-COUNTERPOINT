"""Cold reconstruction of V11 registration, probes, deployments and paired inference.

The predictor and comparator use the pre-existing independent implementation.
Use tools.native_sentinel to check every saved case and tick against the C99 port.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import gzip
import json
import os
from pathlib import Path
from time import perf_counter

import numpy as np

from tools import audit_balance as old
from tools.audit_pinpoint import compare, digest
from tools.audit_v2 import read, check
from tools.sentinel_wiring import ARMS,COMMON,NEW,Predictor

ROOT = old.ROOT
BUDGETS = (1,2,4,8)
CHECKS = ("dispatch","interlock","amend","unfilled","ticket","release","rewrite","absent")
SUITES = dict(long=CHECKS[:4],short=CHECKS[4:],double=old.PRIMARY,single=old.v9.PRIMARY)
CELLS = old.CELLS+CHECKS


def registration(run):
    receipt = read(run/"receipt.json")
    files = {p.relative_to(run).as_posix():digest(p) for p in run.rglob("*")
             if p.is_file() and p!=run/"receipt.json" and not p.name.endswith(".tmp")}
    check(receipt["sha256"]==files,"extra, modified or missing results")
    freeze = read(ROOT/"configs/freeze-v11.json")
    header = read(run/"start.json")
    check(header["mode"] in ("development","locked"),"invalid run kind")
    dev = header["mode"]=="development"
    check(freeze["files"]==header["files"],"changed sources")
    required = {"configs/sentinel-v11.json","configs/sentinel-policy.json","PROTOCOL-v11.md",
                "docs/v11-cohort.md","tools/train_sentinel.py","delta/replay.py","balance/replay.py",
                "balance/stats.py","prism/replay.py","tools/verify_v2.py"}
    required.update("sentinel/"+k+".py" for k in ("campaign","replay","scoring","cohort","training",
                    "stats","batch","storage","practice","survey","optimize"))
    required.update(f"runs/v{k}/receipt.json" for k in range(2,11))
    check(required<=set(header["files"]),"incomplete source registration")
    for name,value in header["files"].items():
        check(digest(ROOT/name)==value,"changed registered file "+name)
    config = read(ROOT/"configs/sentinel-v11.json")
    seeds = list(range(27001,27257) if dev else range(401001,417385))
    if dev:
        config["bootstrap"] = 128
    config["seeds"] = seeds
    check(header["config"]==config and len(seeds)==config["development_seeds" if dev else "training_seeds"]
          and seeds[0]==config["development_first" if dev else "first_seed"] and
          config["version"]==11 and config["budgets"]==list(BUDGETS) and config["focal"]==[1,2] and
          config["primary"]==1 and config["bootstrap"]==(128 if dev else 2000) and
          config["bootstrap_seed"]==37329486 and config["validation"]["n"]==2048 and
          config["development"]["n"]==256 and config["locked"]==dict(key=1409221067,
          history_blocks=4,history_n=4096,crossings=2) and
          config["gate"]==dict(gain=.1,absolute=.9,loss=.02,bytes=512),"wrong design")
    check(list(config["panels"])==list(COMMON),"wrong panel order")
    for panel,row in config["panels"].items():
        check(tuple(row["arms"])==ARMS and row["common"]==COMMON[panel],"unmatched panel")
    if not dev:
        check(freeze["time"]<=header["started"] and
              freeze["development"]==digest(ROOT/"runs/v11-dev/receipt.json"),"wrong freeze")
    selection = read(run/"selection.json")
    acquisition = read(run/"acquisition.json")
    completion = read(run/"training.json.gz")
    check(completion["programs"]==files["tables.bin"] and completion["ids"]==files["ids.bin"] and
          completion["shape"]==[len(seeds),len(COMMON),4,len(ARMS)] and
          completion["checkpoints"]=={str(i):files[f"seeds/{i}.json.gz"] for i in seeds} and
          selection["training"]==files["training.json.gz"] and
          acquisition["selection"]==files["selection.json"] and
          header["started"]<=completion["latest"]<=selection["time"]<=acquisition["time"]
          <=receipt["finished"],"checkpoint or selection mismatch")
    tables = old.Registry((run/"tables.bin").read_bytes(),read(run/"products.json"))
    check(len(tables.tables)==24 and tables.exact.tolist()==[True]+[False]*23,
          "expected one exact table and 23 imperfect ones")
    ids = np.fromfile(run/"ids.bin",np.uint8).reshape(completion["shape"])
    check(ids.max()<24,"table index out of range")
    return config,ids,len(files)


@lru_cache(1)
def predictor():
    return Predictor()


def inspect_seed(job):
    run,seed = job
    info = read(run/"seeds"/f"{seed}.json.gz")
    check(info["seed"]==seed and tuple(info["logs"])==tuple(info["costs"])==tuple(COMMON),
          "unmatched checkpoint")
    model = predictor()
    check(b"".join(model.registry)==(run/"tables.bin").read_bytes(),"different CPT1 bytes")
    verified = bytearray()
    fallback = []
    counts = np.zeros((len(COMMON),len(ARMS),2),np.int64)
    for k,p in enumerate(COMMON):
        ids,unseen = model.examine(seed,p,info["logs"][p],info["costs"][p])
        verified.extend(ids)
        if unseen:
            fallback.append(p)
        for j,a in enumerate(ARMS):
            row = info["costs"][p]["8"][a]
            counts[k,j] = row["labels"],row["ticks"]
    check(verified.hex()==info["ids"],"changed slot")
    return bytes(verified),info["time"],info["seconds"],fallback,counts


def audit_seeds(run,cfg,ids,workers):
    start = read(run/"start.json")["started"]
    manifest = read(run/"training.json.gz")
    last,elapsed = start,0.
    counts = np.zeros((len(COMMON),len(ARMS),2),np.int64)
    novel = dict.fromkeys(COMMON,0)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = ((run,s) for s in cfg["seeds"])
        for i,(raw,time,seconds,extra,costs) in enumerate(pool.map(inspect_seed,jobs,chunksize=8)):
            check(raw==ids[i].tobytes() and start<=time and seconds>0,"bad checkpoint")
            last,elapsed = max(time,last),elapsed+seconds
            counts += costs
            for p in extra:
                novel[p] += 1
            if (i+1)%256==0:
                print(f"Independently replayed {i+1}/{len(ids)} seeds",flush=True)
    check(last==manifest["latest"] and elapsed==manifest["seconds"],"timing totals")
    check((counts[:,:,0]==counts[:,0:1,0]).all(),"unequal label counts")
    return dict(seeds=len(ids),verified_deployments=int(ids.size),
                physical_questions=len(ids)*len(COMMON)*len(ARMS)*16,
                labels_per_arm=int(counts[:,0,0].sum()),catalogue_misses=novel,
                input_ticks_at_8=dict(zip(ARMS,counts[:,:,1].sum(axis=0).tolist())))

def selection(run,ids):
    """Choose from per-controller validation totals with stable registered ties."""
    saved = read(run/"selection.json")
    scores = saved["scores"]
    winners = {}
    for i,p in enumerate(COMMON):
        values = {}
        for a,name in enumerate(ARMS):
            trials = ids[:,i,0,a]
            def pool(metric):
                result = np.array([sum(r[c][metric] for c in ("id","unknown")) for r in scores])
                return int(result[trials].sum())
            n = pool("groups")
            values[name] = [pool(metric)/n for metric in ("complete","successes")]
        choices = {a:max((b for b in ARMS if b!=a),key=values.get)
                   for a in ("targeted","standard")}
        winners[p] = dict(validation=values,winner=choices)
    check(winners==saved["choices"],"unreproducible validation selection")
    return {p:r["winner"] for p,r in winners.items()}


def shard_names(dev):
    """Expected input sharding independent of the stored audit."""
    if dev:
        yield "pilot-history",old.CELLS,256
        for c in CHECKS:
            yield "pilot-"+c,(c,),256
    else:
        for k in range(4):
            yield "prior-"+str(k),old.CELLS,4096
        for c in CHECKS:
            for k in range(2):
                yield f"{c}-{k}",(c,),32768


def collect(run,dev):
    """Recover joint program outcomes in archive order from the first error bytes."""
    scores = read(run/"scores.json.gz")
    inputs = read(run/"inputs.json")
    expected = {c:256 if dev else 65536 if c in CHECKS else 16384 for c in CELLS}
    check(len(scores)==24 and inputs["counts"]==expected and
          inputs["groups"]==sum(expected.values()),"incomplete family set")
    blocks = {c:[] for c in CELLS}
    for name,columns,n in shard_names(dev):
        path = run/"cases"/(name+".bin.gz")
        record = read(path.with_suffix(".json"))
        check(record["sha256"]==digest(path) and record["inputs"]==digest(
              run/"inputs"/(name+".json.gz")),"unlinked shard")
        data = np.frombuffer(gzip.decompress(path.read_bytes()),"<u2")
        complete = (data.reshape(24,len(columns),n,2,2)[...,1]==65535).all(axis=3)
        for i,c in enumerate(columns):
            blocks[c].append(complete[:,i].T.copy())
    clean = {c:np.concatenate(pieces) for c,pieces in blocks.items()}
    for c,rows in clean.items():
        check(len(rows)==expected[c] and rows.sum(axis=0).tolist()==[x[c]["complete"] for x in scores]
              and all(x[c]["groups"]==len(rows) for x in scores),"first errors disagree with scores")
        check(rows[:,0].all(),"exact table missed a pair")
    return clean


def binomial(w,t,l,positive):
    from scipy.special import betaincinv
    n,d = w+t+l,w+l
    upper = float(betaincinv(l+1,n-l,.95)) if l<n else 1.
    lower = float(betaincinv(w,l+1,.05)) if w else (0. if d else None)
    return dict(consistent=bool(positive and d/n>=.1 and w/d>=.8 and lower>.5 and upper<=.05),
                strict=bool(positive and w/n>=.8),informative=d,
                win_share=w/d if d else None,loss_upper95=upper,win_lower95=lower)


class Bootstrap:
    """Independently aggregate original seed draws with exact bincounts."""
    def __init__(self,cfg,clean):
        self.draws = cfg["bootstrap"]
        self.n = len(cfg["seeds"])
        self.clean = clean
        self.totals = np.array([clean[c].sum(0) for c in CELLS],np.int64)
        self.sizes = np.array([len(clean[c]) for c in CELLS])
        stream,*self.streams = np.random.SeedSequence(cfg["bootstrap_seed"]).spawn(5)
        rng = np.random.default_rng(stream)
        self.weights = np.zeros((self.draws,self.n),np.uint8)
        for i in range(0,self.draws,32):
            group = self.weights[i:i+32]
            x = rng.multinomial(self.n,np.full(self.n,1/self.n),size=len(group))
            check(x.max()<256,"large seed weight")
            group[:] = x

    @lru_cache(512)
    def counts(self,raw):
        slots = np.frombuffer(raw,np.uint8)
        grouped = np.empty((self.draws,24),np.int64)
        for i,w in enumerate(self.weights):
            grouped[i] = np.bincount(slots,weights=w,minlength=24)
        check((grouped.sum(axis=1)==self.n).all(),"seed weights lost")
        return grouped

    def suite(self,families):
        self.families = families
        self.draw = np.zeros((self.draws,24),np.int64)
        success = np.concatenate([self.clean[c] for c in families]).astype(np.int64)
        self.npairs = len(success)
        self.truth = success.sum(axis=0)
        self.only = self.truth[:,None]-success.T@success
        for c,stream in zip(families,self.streams,strict=True):
            # Pack 24 booleans little-endian, append a zero high byte, then
            # sort counted words numerically to reproduce the draw order.
            y = self.clean[c]
            raw = np.packbits(y,axis=1,bitorder="little")
            words = np.pad(raw,((0,0),(0,1))).view("<u4").ravel()
            _,idx,n = np.unique(words,return_index=True,return_counts=True)
            rng = np.random.default_rng(stream)
            self.draw += rng.multinomial(len(y),n/len(y),size=self.draws)@y[idx].astype(np.int64)
        self.summary.cache_clear()

    @lru_cache(512)
    def summary(self,raw):
        slots = np.frombuffer(raw,np.uint8)
        weights = self.counts(raw)
        fixed = np.bincount(slots,minlength=24)
        trials = np.stack([self.draw@fixed,(weights*self.draw).sum(1),weights@self.truth])
        return self.truth[slots],trials,self.totals@fixed

    def verify(self,section,method,peer,a,b,row):
        x,boot,p = self.summary(a.tobytes())
        y,base,q = self.summary(b.tobytes())
        denom = self.n*self.npairs
        interval = np.percentile((boot-base)/denom,[2.5,97.5],axis=1).T.tolist()
        delta = x-y
        w,t,l = (int((np.sign(delta)==k).sum()) for k in (1,0,-1))
        exact = (a==0).astype(int)-(b==0)
        def split(values):
            return dict(zip(("wins","ties","losses"),[int((values==k).sum()) for k in (1,0,-1)]))
        by = dict(zip(CELLS,((p-q)/(self.n*self.sizes)).tolist()))
        gap = int(delta.sum())
        loo = ((gap-delta)/((self.n-1)*self.npairs))
        record = dict(candidate=method,comparator=peer,targeted=int(x.sum())/denom,
                      baseline=int(y.sum())/denom,gain=gap/denom,wins=w,ties=t,losses=l,
                      ci95=interval[0],crossed95=interval[1],seed95=interval[2],
                      only_targeted=int(self.only[a,b].sum()),only_baseline=int(self.only[b,a].sum()),
                      leave_one_out_range=[float(loo.min()),float(loo.max())],
                      exact_counts=split(exact),by_cell=by)
        check(set(record)==set(row),section+" contrast fields")
        compare(row,record,section)
        good = interval[1][0]>0 and all(by[c]>0 for c in self.families)
        return binomial(w,t,l,good)

def inference(run,cfg,ids):
    dev = read(run/"start.json")["mode"]=="development"
    leaders = selection(run,ids)
    clean = collect(run,dev)
    bootstrap = Bootstrap(cfg,clean)
    checked = 0
    for name,families in SUITES.items():
        archive = read(run/(name+"-contrast.json.gz"))
        saved = read(run/(name+"-decision.json"))
        subject = "targeted" if name in ("long","short") else "standard"
        bootstrap.suite(families)
        check(archive["focus"]==subject and tuple(archive["families"])==families and
              archive["cases"]==bootstrap.npairs and set(archive["panels"])==set(saved)
              ==set(COMMON),"missing suite comparisons")
        for i,panel in enumerate(COMMON):
            report = archive["panels"][panel]
            check(set(report)=={"1","2"},"wrong budgets")
            gates = {}
            for k,b in enumerate(("1","2")):
                tests = {}
                for method in (*NEW,"balanced"):
                    peers = ARMS if method==subject else ("guarded","local")
                    for peer in peers:
                        if peer==method:
                            continue
                        tag = method+"-"+peer
                        slot = f"{name}/{panel}/{b}/{tag}"
                        a,y = (ids[:,i,k,ARMS.index(q)] for q in (method,peer))
                        tests[tag] = bootstrap.verify(slot,method,peer,a,y,report[b][tag])
                        checked += 1
                check(set(report[b])==set(tests),"unexpected contrast")
                gates[b] = tests
            passes = {peer:all(test[subject+"-"+peer]["consistent"] for test in gates.values())
                      for peer in ("local","guarded")}
            strict = all(test[subject+"-guarded"]["strict"] for test in gates.values())
            promotion = all(passes.values())
            for peer in ("local","guarded","random",leaders[panel][subject]):
                r = report["1"][subject+"-"+peer]
                promotion &= (r["gain"]>=.1-1e-12 and r["targeted"]>=.9-1e-12 and
                              r["ci95"][0]>0 and all(r["by_cell"][c]>=-.02-1e-12 for c in old.FAMILIAR))
            decision = dict(gates=gates,consistent=passes,strict=strict,promotion=promotion)
            compare(saved[panel],decision,f"{name}/{panel}")
        print("Checked intervals, contrasts and decisions for",name,flush=True)
    return dict(groups=sum(map(len,clean.values())),programs=24,comparisons=checked,
                intervals=3*checked,replicates=cfg["bootstrap"],families=len(clean))


def audit(run,workers):
    cfg,ids,entries = registration(run)
    cases = inference(run,cfg,ids)
    details = audit_seeds(run,cfg,ids,workers)
    return dict(version=11,receipt=digest(run/"receipt.json"),entries=entries,
                checker=digest(Path(__file__)),questions=digest(ROOT/"tools/sentinel_wiring.py"),
                **cases,**details)


def save_audit(path,run,data):
    check(not path.resolve().is_relative_to(run.resolve()),"choose output outside the archive")
    if path.exists():
        check(read(path)==data,"existing audit differs")
    else:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("x",encoding="utf8",newline="\n") as f:
            json.dump(data,f,indent=2)
            f.write("\n")


if __name__=="__main__":
    for var in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[var]="1"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--workers",type=int,choices=range(1,5),default=2)
    args = parser.parse_args()
    start = perf_counter()
    data = audit(args.run,args.workers)
    save_audit(args.out,args.run,data)
    print("Verified",data["verified_deployments"],"deployments in",round(perf_counter()-start,2),"s")
