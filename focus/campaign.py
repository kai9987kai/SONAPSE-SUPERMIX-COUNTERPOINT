"""Offline paired evaluation with immutable training checkpoints."""
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache
import gzip
from pathlib import Path
import platform
from time import perf_counter

import numpy as np

from challenge import domain, learn
from counterpoint.export import decode, encode
from counterpoint.io import ROOT, digest, index, packed, read, save, unpack, utc, write
from frontier import campaign as v3
from frontier.campaign import (answer, bind, check, check_manifest, model_bytes,
                               programs, require, select)
from tools.verify_v2 import product
from . import cohort, replay, stats

CONFIG = ROOT / "configs/focus-v4.json"
FREEZE = ROOT / "configs/freeze-v4.json"


def sources():
    files = [CONFIG, ROOT/"PROTOCOL-v4.md", ROOT/"tools/verify_v2.py",
             ROOT/"data/manifest.json", ROOT/"runs/v2/receipt.json", ROOT/"runs/v3/receipt.json"]
    for name in ("counterpoint", "challenge", "frontier", "focus"):
        files.extend(sorted((ROOT/name).glob("*.py")))
    return {p.relative_to(ROOT).as_posix():digest(p) for p in files}


def freeze(dev):
    check(dev)
    header = read(dev/"start.json")
    files = sources()
    require(header["mode"] == "development" and header["files"] == files, "stale development run")
    if FREEZE.exists():
        require(read(FREEZE)["files"] == files, "use a new registration")
        return
    save(FREEZE, {"time":utc(), "files":files, "development":digest(dev/"receipt.json")})


def audit_log(log, seed, cfg):
    costs = v3.audit_log(log, seed, cfg)
    require(log["arms"]["weighted"] == log["arms"]["refit"], "refit query mismatch")
    return costs


def train(folder, seed, cfg, verify):
    stamp = folder/"checkpoint.json"
    if verify or stamp.exists():
        check(folder,stamp.name)
        require(read(stamp)["seed"] == seed, "wrong checkpoint")
        if not verify:
            return
        log = unpack(folder/"labels.json.gz")
        costs = audit_log(log, seed, cfg)
        queries = iter(log["common"]+[p for a in cfg["arms"] for p in log["arms"][a]["labels"]])
        def recorded(word):
            question, y = next(queries)
            require(list(word)==question, "transcript order changed")
            return y
        fitted, reproduced = replay.fit(recorded,seed,cfg["budgets"])
        require(next(queries,None) is None and reproduced == log, "transcript mismatch")
        require(model_bytes(fitted,cfg)==(folder/"models.bin").read_bytes(), "learned bytes changed")
        require(costs == read(folder/"costs.json"), "incorrect costs")
        return
    require(not (folder/"cases.gz").exists(), "missing trained checkpoint")
    started = perf_counter()
    fitted,log = replay.fit(answer, seed, cfg["budgets"])
    costs = audit_log(log, seed, cfg)
    write(folder/"models.bin", model_bytes(fitted,cfg))
    write(folder/"labels.json.gz", packed(log))
    save(folder/"costs.json", costs)
    save(stamp, {"seed":seed, "time":utc(), "seconds":perf_counter()-started,
                 "sha256":index(folder)})


def get_groups(out, cfg, split, verify, past):
    path = out/(split+".json.gz")
    record = out/(split+"-audit.json")
    rows = cohort.generate(split, **cfg[split])
    if verify or path.exists():
        require(unpack(path)==rows, "cached cohort mismatch")
    else:
        require(not record.exists(), "missing saved cohort")
        write(path,packed(rows))
    audit = cohort.audit(rows,split,cfg[split]["n"])
    words = {bytes(w) for row in rows for w in row["words"]}
    require(len(words) == len(rows)*2 and not words.intersection(past), "repeated history")
    require(min(map(len,words)) > max(map(len,learn.ACCESS))+4, "overlap with training")
    past.update(words)
    bind(record,audit,verify)
    return rows


def previous_words():
    result = v3.previous_words()
    root = ROOT/"runs/v3"
    hashes = read(root/"receipt.json")["sha256"]
    for name in ("development","validation","locked"):
        path = root/(name+".json.gz")
        require(digest(path)==hashes[path.name], "changed V3 evaluation inputs")
        result.update(bytes(w) for g in unpack(path) for w in g["words"])
    return result


def assess(cfg, matrices, cells, winner):
    g = cfg["gate"]
    report, gates = {}, {}
    for budget in cfg["focal"]:
        b = str(budget)
        report[b], gates[b] = {}, {}
        for arm in cfg["arms"]:
            if arm == "targeted":
                continue
            result = stats.contrast(matrices[b,"targeted"], matrices[b,arm], cells,
                                    cfg["bootstrap"], cfg["bootstrap_seed"])
            report[b][arm] = dict(result, candidate="targeted", comparator=arm, metric="complete")
            gates[b][arm] = stats.gate(result, g["win_rate"])["pass"]
        print("Compared budget", b, flush=True)
    consistent = all(gates[str(b)][a] for b in cfg["required"] for a in ("weighted","predictive"))

    def passes(t):
        return (t["gain"]+1e-12 >= g["gain"] and t["ci95"][0] > 0 and
                t["targeted"]+1e-12 >= g["absolute"] and
                min(t["by_cell"][k] for k in ("id","unknown"))+1e-12 >= -g["loss"])

    promoted = consistent and all(passes(report[str(cfg["primary"])][arm])
                                  for arm in ("weighted","predictive","random",winner))
    return report, dict(consistent=consistent, gates=gates, promotion=promoted)


def evaluate(out, cfg, groups, verify, winner):
    batch = cohort.Batch(groups)
    cells = np.array([g["cell"] for g in groups])
    controls = batch.score(domain.table())[0]
    require(all(v["complete"]==v["groups"] for v in controls.values()), "invalid reference")
    bind(out/"controls.json",controls,verify)
    n = len(cfg["seeds"])
    matrices = {(str(b),a):np.empty((n,len(groups)),dtype=bool)
                for b in cfg["focal"] for a in cfg["arms"]} if winner else {}
    scores, proofs = {}, {}

    @lru_cache(maxsize=512)
    def score(program):
        table = decode(program)
        summary,cases = batch.score(table)
        visited,witness = product(table)
        return summary,cases.tobytes(),(cases[:,:,1] == -1).all(1),dict(visited=visited,witness=witness)

    # Merge aliases within a seed before parallel scoring. Every fitted table
    # retains its original slot and complete signed-byte case archive.
    with ThreadPoolExecutor(max_workers=3) as workers:
        for i,seed in enumerate(map(str,cfg["seeds"])):
            doc, proof, pieces = {}, {}, []
            models = programs(out,cfg,seed)
            unique = dict.fromkeys(raw for arms in models.values() for raw in arms.values())
            results = dict(zip(unique, workers.map(score,unique)))
            for b,arms in models.items():
                doc[b],proof[b] = {},{}
                for arm,program in arms.items():
                    summary,raw,complete,witness = results[program]
                    doc[b][arm],proof[b][arm] = summary,witness
                    pieces.append(raw)
                    if (b,arm) in matrices:
                        matrices[b,arm][i] = complete
            raw = b"".join(pieces)
            path = out/seed/"cases.gz"
            if verify or path.exists():
                require(gzip.decompress(path.read_bytes())==raw,"saved first errors changed")
            else:
                write(path,gzip.compress(raw,compresslevel=2,mtime=0))
            scores[seed],proofs[seed] = doc,proof
            if (i+1)%16 == 0 or i+1==n:
                print(f"Evaluated {i+1}/{n} seeds",flush=True)
    score.cache_clear()
    path = out/"scores.json.gz"
    if verify or path.exists():
        require(unpack(path)==scores, "stored cell counts changed")
    else:
        write(path,packed(scores))
    bind(out/"products.json",proofs,verify)
    if winner:
        report,decision = assess(cfg,matrices,cells,winner)
        bind(out/"contrast.json",report,verify)
        bind(out/"decision.json",decision,verify)
        print("Decisions",decision,flush=True)


def _train_one(job):
    train(*job)


def execute(out, development=False, verify=False):
    start = perf_counter()
    out = Path(out)
    cfg,files = read(CONFIG),sources()
    if verify:
        check(out)
        development = read(out/"start.json")["mode"]=="development"
    mode = "development" if development else "locked"
    require(cfg["arms"] == list(replay.ARMS), "different training arms")
    if development:
        cfg["seeds"] = cfg["dev_seeds"]
    else:
        require(read(FREEZE)["files"]==files,"frozen source changed")
    header = out/"start.json"
    if header.exists():
        old = read(header)
        require((old["config"], old["mode"], old["files"]) == (cfg,mode,files),"run mismatch")
        if not verify and (out/"receipt.json").exists():
            check(out)
            print("Already sealed. No new acquisition.")
            return
    else:
        require(not verify and (not out.exists() or not any(out.iterdir())), "need fresh output")
        save(header,{"mode":mode,"config":cfg,"files":files,"started":utc(),
                     "python":platform.python_version(),"numpy":np.__version__,
                     "platform":platform.platform()})
    ref = out/"reference.cpt"
    if verify or ref.exists():
        require(ref.read_bytes()==encode(domain.table()),"reference mismatch")
    else:
        write(ref,encode(domain.table()))
    jobs = [(out/str(seed), seed, cfg, verify) for seed in cfg["seeds"]]
    with ProcessPoolExecutor(max_workers=3) as workers:
        for i,_ in enumerate(workers.map(_train_one,jobs), start=1):
            if i%16==0 or i==len(jobs):
                print(f"Checked {i}/{len(jobs)} checkpoints",flush=True)
    if not verify and perf_counter()-start > 900:
        print("Reached training time limit, resume the same command.")
        return
    past = previous_words()
    groups = get_groups(out,cfg,"development",verify,past)
    winner = None
    if not development:
        val = get_groups(out,cfg,"validation",verify,past)
        winner = select(out,cfg,val,verify)
        print("Selected",winner,flush=True)
        groups = get_groups(out,cfg,"locked",verify,past)
    evaluate(out,cfg,groups,verify,winner)
    require(files==sources(),"campaign source changed")
    if not verify:
        save(out/"receipt.json",{"finished":utc(),"seconds":perf_counter()-start,"sha256":index(out)})
    print("Verified" if verify else "Sealed",len(check_manifest(out)),"files in",
          round(perf_counter()-start,2),"seconds")
