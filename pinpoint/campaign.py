"""Offline paired evaluation with immutable training checkpoints."""
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache
import gzip
from pathlib import Path
import platform
from time import perf_counter

import numpy as np

from challenge import domain, learn, measure
from counterpoint.export import decode, encode
from counterpoint.io import ROOT, digest, index, packed, read, save, unpack, utc, write
from focus import campaign as v4
from frontier.campaign import (answer, bind, check, check_manifest, model_bytes, require, WIDTH)
from tools.verify_v2 import product
from . import cohort, replay, stats

CONFIG = ROOT / "configs/pinpoint-v5.json"
FREEZE = ROOT / "configs/freeze-v5.json"


def sources():
    files = [CONFIG, ROOT/"PROTOCOL-v5.md", ROOT/"tools/verify_v2.py",
             ROOT/"data/manifest.json", ROOT/"runs/v2/receipt.json", ROOT/"runs/v3/receipt.json",
             ROOT/"runs/v4/receipt.json"]
    for name in ("counterpoint", "challenge", "frontier", "focus", "pinpoint"):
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


def audit_panel(log, seed, cfg, panel):
    """Validate actual paid information, independent of the acquisition heuristic."""
    base,pool,screen = learn.plan(seed)
    shared = [p+q for p in learn.ACCESS for q in (*learn.PROBES,(11,))]
    shared += [learn.probe_word(x,j) for x in base for j in range(3)]
    if panel["common"] == 153:
        shared += [learn.probe_word(x,screen[x]) for x in pool]
    else:
        screen = {}
    def replies(words):
        return [[list(w),answer(w)] for w in words]
    require(len(shared)==panel["common"] and log["common"]==replies(shared), "invalid common transcript")
    require(list(log["arms"]) == panel["arms"], "arm order mismatch")
    eligible = {(s,e,j) for s,e in learn.EDGES for j in range(3)
                if (s,e) not in learn.TREE and (s,e) not in base and screen.get((s,e)) != j}
    costs = {str(b):{} for b in cfg["budgets"]}
    limit = max(cfg["budgets"])
    for arm,record in log["arms"].items():
        path = list(map(tuple,record["order"]))
        if arm == "predictive":
            require(len(path) == len(set(path)) == limit and set(path) <= set(pool), "invalid edge")
            path = [(*x,j) for x in path for j in range(3) if j != screen[x]]
        require(len(path)==len(set(path))==2*limit and set(path)<=eligible,"invalid paid coordinate")
        words = [learn.probe_word((s,e),j) for s,e,j in path]
        require(record["labels"] == replies(words), "incorrect paid answers")
        for b in cfg["budgets"]:
            calls = shared + words[:2*b]
            costs[str(b)][arm] = dict(labels=len(calls),unique=len(set(calls)),ticks=sum(map(len,calls)))
    for a,b in [("matched","refit"),("targeted","steer")]:
        require(log["arms"][a] == log["arms"][b], "unmatched ablation questions")
    return costs


def train(folder, seed, cfg, verify):
    stamp = folder/"checkpoint.json"
    panels = cfg["panels"]
    original = None
    if verify or stamp.exists():
        check(folder,stamp.name)
        require(read(stamp)["seed"] == seed, "wrong checkpoint")
        if not verify:
            return
        original = unpack(folder/"labels.json.gz")
    started = perf_counter()
    logs,costs,blocks = {},{},[]
    for name,panel in panels.items():
        if verify:
            transcript = original[name]
            queries = iter(transcript["common"]+[p for a in panel["arms"]
                                                 for p in transcript["arms"][a]["labels"]])
            def recorded(word):
                question,y = next(queries)
                require(list(word)==question,"changed question order")
                return y
        learned,log = replay.fit(recorded if verify else answer,seed,cfg["budgets"],name)
        if verify:
            require(next(queries,None) is None and log==original[name],"replay mismatch")
        costs[name] = audit_panel(log,seed,cfg,panel)
        logs[name] = log
        blocks.append(model_bytes(learned,{**cfg,"arms":panel["arms"]}))
    require(logs["standard"]["common"][:99]==logs["lean"]["common"],"prefix mismatch")
    raw = b"".join(blocks)
    if verify:
        require(raw==(folder/"models.bin").read_bytes(), "controller bytes changed")
        require(costs==read(folder/"costs.json"), "costs changed")
        return
    write(folder/"models.bin", raw)
    write(folder/"labels.json.gz", packed(logs))
    save(folder/"costs.json", costs)
    save(stamp, {"seed":seed,"time":utc(),"seconds":perf_counter()-started,"sha256":index(folder)})


def registry(out,cfg,verify):
    """Intern identical programs without merging trials or uncertainty weights."""
    tables = {}
    ids = {p:{} for p in cfg["panels"]}
    for s in map(str,cfg["seeds"]):
        programs = (out/s/"models.bin").read_bytes()
        ptr = 0
        for p,panel in cfg["panels"].items():
            ids[p][s] = {}
            for b in map(str,cfg["budgets"]):
                ids[p][s][b] = {}
                for a in panel["arms"]:
                    raw = programs[ptr:ptr+WIDTH]
                    require(len(raw)==WIDTH,"truncated program")
                    ids[p][s][b][a] = tables.setdefault(raw,len(tables))
                    ptr += WIDTH
        require(ptr==len(programs),"trailing program bytes")
    bind(out/"ids.json",ids,verify)
    path = out/"tables.bin"
    if verify or path.exists():
        require(path.read_bytes()==b"".join(tables),"archive mismatch")
    else:
        write(path,b"".join(tables))
    return ids,list(tables)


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
    result = v4.previous_words()
    root = ROOT/"runs/v4"
    hashes = read(root/"receipt.json")["sha256"]
    for name in ("development","validation","locked"):
        path = root/(name+".json.gz")
        require(digest(path)==hashes[path.name], "changed V4 evaluation inputs")
        result.update(bytes(w) for g in unpack(path) for w in g["words"])
    return result


def select(out,cfg,groups,ids,tables,verify):
    batch = cohort.Batch(groups)
    choices = {}
    @lru_cache(None)
    def count(i):
        return batch.score(decode(tables[i]))[0]
    bindings = {s:digest(out/s/"checkpoint.json") for s in map(str,cfg["seeds"])}
    for name,panel in cfg["panels"].items():
        peers = panel["arms"][1:]
        scores = {s:{a:count(ids[name][s][str(cfg["primary"])][a]) for a in peers}
                  for s in bindings}
        choices[name] = measure.selection(scores,{"controls":peers})
    path = out/"selection.json"
    marker = out/"acquisition.json"
    if not verify and not path.exists():
        require(not marker.exists() and not (out/"locked.json.gz").exists(), "premature evaluation")
        save(path,{"time":utc(), "checkpoints":bindings, **choices})
    orig = read(path)
    require(orig=={"time":orig["time"],"checkpoints":bindings,**choices}, "validation changed")
    require(all(read(out/s/"checkpoint.json")["time"] <= orig["time"] for s in bindings),
            "validation preceded checkpoints")
    if not verify and not marker.exists():
        require(not (out/"locked.json.gz").exists(), "missing acquisition record")
        save(marker,{"time":utc(),"selection":digest(path)})
    marker = read(marker)
    require(marker["time"] >= orig["time"] and marker["selection"] == digest(path),
            "selection binding mismatch")
    return {p:v["winner"] for p,v in choices.items()}


def assess(cfg,name,winner,ids,flags,proofs,cells):
    g = cfg["gate"]
    report,gates = {},{}
    exact = np.array([p["witness"]==[] for p in proofs],np.int8)
    for b in map(str,cfg["focal"]):
        report[b],gates[b] = {},{}
        def panel(arm):
            idx = [rows[b][arm] for rows in ids.values()]
            return np.unpackbits(flags[idx],axis=1,count=len(cells)).view(bool),exact[idx]
        target,absolute = panel("targeted")
        for peer in cfg["panels"][name]["arms"][1:]:
            scores,correct = panel(peer)
            comparison = stats.contrast(target,scores,cells,cfg["bootstrap"],cfg["bootstrap_seed"])
            delta = absolute - correct
            counts = dict(wins=int((delta>0).sum()),ties=int((delta==0).sum()),losses=int((delta<0).sum()))
            report[b][peer] = dict(comparison,candidate="targeted",comparator=peer,
                                   metric="complete",exact_counts=counts)
            gates[b][peer] = stats.gate(comparison)
        print("Compared",name,b,flush=True)
    def passes(r):
        return (r["gain"]+1e-12 >= g["gain"] and r["ci95"][0]>0 and
                r["targeted"]+1e-12 >= g["absolute"] and
                min(r["by_cell"][c] for c in ("id","unknown"))+1e-12 >= -g["loss"])
    tests = {key:all(row["matched"][key] for row in gates.values())
             for key in ("strict","consistent")}
    promoted = tests["consistent"] and all(passes(report[str(cfg["primary"])][peer])
                                            for peer in ("matched","random",winner))
    return report,dict(tests,gates=gates,promotion=promoted)


def evaluate(out,cfg,groups,verify,ids,tables,winners):
    batch = cohort.Batch(groups)
    cells = np.array([g["cell"] for g in groups])
    controls = batch.score(domain.table())[0]
    require(all(v["complete"]==v["groups"] for v in controls.values()),"reference mismatch")
    bind(out/"controls.json",controls,verify)

    def score(raw):
        rows = decode(raw)
        summary,cases = batch.score(rows)
        visited,witness = product(rows)
        return summary,cases,dict(visited=visited,witness=witness)

    path = out/"cases.gz"
    temp = out/"cases.tmp"
    checking = verify or path.exists()
    stream = (gzip.open(path,"rb") if checking else
              gzip.GzipFile(str(temp),"wb",compresslevel=2,mtime=0))
    flags = np.empty((len(tables),(len(cells)+7)//8),np.uint8)
    scores,proofs = [],[]
    with stream, ThreadPoolExecutor(max_workers=3) as workers:
        for start in range(0,len(tables),48):
            for summary,cases,proof in workers.map(score,tables[start:start+48]):
                raw = cases.tobytes()
                if checking:
                    require(stream.read(len(raw))==raw,"saved first errors changed")
                else:
                    stream.write(raw)
                flags[len(scores)] = np.packbits((cases[:,:,1]==-1).all(1))
                scores.append(summary)
                proofs.append(proof)
            if len(scores)%240==0 or len(scores)==len(tables):
                print(f"Scored {len(scores)}/{len(tables)} distinct tables",flush=True)
        if checking:
            require(stream.read(1)==b"","trailing case records")
    if not checking:
        temp.replace(path)
    path = out/"scores.json.gz"
    if verify or path.exists():
        require(unpack(path)==scores,"cell counts changed")
    else:
        write(path,packed(scores))
    bind(out/"products.json",proofs,verify)
    if winners:
        comparisons,decisions = {},{}
        for name,winner in winners.items():
            comparisons[name],decisions[name] = assess(cfg,name,winner,ids[name],flags,proofs,cells)
        bind(out/"contrast.json",comparisons,verify)
        bind(out/"decision.json",decisions,verify)
        print({p:(d["consistent"],d["strict"],d["promotion"]) for p,d in decisions.items()},flush=True)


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
    require(cfg["panels"]=={"standard":{"arms":list(replay.STANDARD),"common":153},
                            "lean":{"arms":list(replay.LEAN),"common":99}}, "different arms")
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
    ids,tables = registry(out,cfg,verify)
    past = previous_words()
    groups = get_groups(out,cfg,"development",verify,past)
    winner = None
    if not development:
        val = get_groups(out,cfg,"validation",verify,past)
        winner = select(out,cfg,val,ids,tables,verify)
        print("Selected",winner,flush=True)
        groups = get_groups(out,cfg,"locked",verify,past)
    evaluate(out,cfg,groups,verify,ids,tables,winner)
    require(files==sources(),"campaign source changed")
    if not verify:
        save(out/"receipt.json",{"finished":utc(),"seconds":perf_counter()-start,"sha256":index(out)})
    print("Verified" if verify else "Sealed",len(check_manifest(out)),"files in",
          round(perf_counter()-start,2),"seconds")
