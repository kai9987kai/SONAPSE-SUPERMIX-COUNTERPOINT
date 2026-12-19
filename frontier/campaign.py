"""One local acquisition, immutable training checkpoints, and read-only replay."""
from functools import lru_cache
import gzip
from pathlib import Path
import platform
from time import perf_counter

import numpy as np

from challenge import domain, learn, measure
from counterpoint.export import decode, encode
from counterpoint.io import ROOT, digest, index, packed, read, save, unpack, utc, write
from tools.verify_v2 import product
from . import cohort, replay, stats

CONFIG = ROOT / "configs/frontier-v3.json"
FREEZE = ROOT / "configs/freeze-v3.json"
WIDTH = 476


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sources():
    files = [CONFIG, ROOT / "PROTOCOL-v3.md", ROOT / "tools/verify_v2.py",
             ROOT / "data/manifest.json", ROOT / "runs/v2/receipt.json"]
    for name in ("counterpoint", "challenge", "frontier"):
        files.extend(sorted((ROOT/name).glob("*.py")))
    return {p.relative_to(ROOT).as_posix():digest(p) for p in files}


def check(root, filename="receipt.json"):
    stamp = read(root/filename)
    skip = (filename, "cases.gz") if filename == "checkpoint.json" else (filename,)
    require(stamp["sha256"] == index(root, skip), f"seal mismatch in {root}")


def bind(path, value, verify):
    if verify or path.exists():
        require(value == read(path), f"reconstruction failed for {path}")
    else:
        save(path, value)


def freeze(dev):
    check(dev)
    header = read(dev/"start.json")
    files = sources()
    require(header["mode"] == "development" and header["files"] == files, "stale development run")
    if FREEZE.exists():
        require(read(FREEZE)["files"] == files, "use a new registration")
        return
    save(FREEZE, {"time":utc(), "files":files, "development":digest(dev/"receipt.json")})


def answer(word):
    return domain.trace(word)[-1]


def audit_log(log, seed, cfg):
    """Validate actual paid information, independent of the acquisition heuristic."""
    base,pool,screen = learn.plan(seed)
    shared = [p+q for p in learn.ACCESS for q in (*learn.PROBES,(11,))]
    shared += [learn.probe_word(x,j) for x in base for j in range(3)]
    shared += [learn.probe_word(x,screen[x]) for x in pool]
    def replies(words):
        return [[list(w),answer(w)] for w in words]
    require(len(shared)==153 and log["common"]==replies(shared), "invalid common transcript")
    require(list(log["arms"]) == cfg["arms"], "arm order mismatch")
    eligible = {(s,e,j) for s,e in learn.EDGES for j in range(3)
                if (s,e) not in learn.TREE and (s,e) not in base and screen.get((s,e)) != j}
    costs = {str(b):{} for b in cfg["budgets"]}
    limit = max(cfg["budgets"])
    for arm,record in log["arms"].items():
        path = list(map(tuple,record["order"]))
        if arm in replay.LEGACY or arm == "paired":
            require(len(path) == len(set(path)) == limit and set(path) <= set(pool), "invalid edge")
            path = [(*x,j) for x in path for j in range(3) if j != screen[x]]
        require(len(path)==len(set(path))==2*limit and set(path)<=eligible,"invalid paid coordinate")
        words = [learn.probe_word((s,e),j) for s,e,j in path]
        require(record["labels"] == replies(words), "incorrect paid answers")
        for b in cfg["budgets"]:
            calls = shared + words[:2*b]
            costs[str(b)][arm] = dict(labels=len(calls),unique=len(set(calls)),ticks=sum(map(len,calls)))
    require(log["arms"]["prior"] == log["arms"]["random"], "different random control transcript")
    return costs


def model_bytes(programs, cfg):
    blocks = [encode(programs[b][arm]) for b in cfg["budgets"] for arm in cfg["arms"]]
    require(all(len(x) == WIDTH <= cfg["gate"]["bytes"] for x in blocks), "controller size")
    return b"".join(blocks)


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


def programs(root, cfg, seed):
    raw = (root/str(seed)/"models.bin").read_bytes()
    require(len(raw) == len(cfg["arms"])*len(cfg["budgets"])*WIDTH, "bad model archive length")
    parts = iter(raw[i:i+WIDTH] for i in range(0,len(raw),WIDTH))
    return {str(b):{arm:next(parts) for arm in cfg["arms"]} for b in cfg["budgets"]}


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
    """Explicitly exclude full histories previously drawn for v2."""
    root = ROOT/"runs/v2"
    hashes = read(root/"receipt.json")["sha256"]
    result = set()
    for name in ["development","validation","locked"]:
        path = root/(name+".json.gz")
        require(digest(path)==hashes[path.name], "changed previous evaluation inputs")
        result.update(bytes(w) for g in unpack(path) for w in g["words"])
    return result


def select(out, cfg, groups, verify):
    batch = cohort.Batch(groups)
    controls = [a for a in cfg["arms"] if a != "targeted"]
    scores, bindings = {}, {}
    for seed in map(str,cfg["seeds"]):
        bindings[seed] = digest(out/seed/"checkpoint.json")
        arms = programs(out,cfg,seed)[str(cfg["primary"])]
        scores[seed] = {a:batch.score(decode(arms[a]))[0] for a in controls}
    chosen = measure.selection(scores,{"controls":controls})
    path = out/"selection.json"
    marker = out/"acquisition.json"
    if not verify and not path.exists():
        require(not marker.exists() and not (out/"locked.json.gz").exists(), "premature evaluation")
        save(path,{"time":utc(), "checkpoints":bindings, **chosen})
    orig = read(path)
    require(orig=={"time":orig["time"],"checkpoints":bindings,**chosen}, "validation changed")
    require(all(read(out/s/"checkpoint.json")["time"] <= orig["time"] for s in bindings),
            "validation preceded checkpoints")
    if not verify and not marker.exists():
        require(not (out/"locked.json.gz").exists(), "missing acquisition record")
        save(marker,{"time":utc(),"selection":digest(path)})
    marker = read(marker)
    require(marker["time"] >= orig["time"] and marker["selection"] == digest(path),
            "selection binding mismatch")
    return chosen["winner"]


def assess(cfg, matrices, cells, winner):
    """Select comparisons before computing any effects. Never select on held-out scores."""
    output = {}
    for name,arm,metric in (("primary","predictive","complete"), ("pool","random","complete"),
                             ("strongest",winner,"complete"), ("previous","previous","complete"),
                             ("restricted","predictive","complete"), ("terminal","predictive","successes")):
        candidate = "paired" if name == "restricted" else "targeted"
        result = stats.contrast(matrices[candidate,metric],matrices[arm,metric],cells,
                                cfg["bootstrap"],cfg["bootstrap_seed"])
        output[name] = dict(result,candidate=candidate,comparator=arm,metric=metric)
    g = cfg["gate"]
    def consistent(t):
        return (t["wins"] >= len(cfg["seeds"])*g["win_rate"] and t["crossed95"][0] > 0
                and all(t["by_cell"][c] > 0 for c in stats.SHIFTS))
    def passes(t):
        return (t["gain"]+1e-12 >= g["gain"] and t["ci95"][0] > 0 and
                t["targeted"]+1e-12 >= g["absolute"] and
                min(t["by_cell"][k] for k in ("id","unknown"))+1e-12 >= -g["loss"])
    criteria = {name:consistent(output[name]) for name in ("primary","pool")}
    return output, {"consistent":all(criteria.values()),"by_design":criteria,
                    "promotion":all(criteria.values()) and all(passes(output[k]) for k in
                                                               ("primary","pool","strongest"))}


def evaluate(out, cfg, groups, verify, winner):
    batch = cohort.Batch(groups)
    cells = np.array([g["cell"] for g in groups])
    reference = domain.table()
    controls = batch.score(reference)[0]
    require(all(v["complete"]==v["groups"] for v in controls.values()), "invalid reference")
    bind(out/"controls.json",controls,verify)
    n = len(cfg["seeds"])
    matrices = {(arm,m):np.empty((n,len(groups)),dtype=bool)
                for arm in cfg["arms"] for m in ("complete","successes")}
    scores, proofs = {}, {}
    @lru_cache(maxsize=256)
    def score(program):
        table = decode(program)
        summary,cases = batch.score(table)
        visited,witness = product(table)
        return summary,cases,dict(visited=visited,witness=witness)
    # Cases are covered by the final seal, separately from the training checkpoint.
    for i, seed in enumerate(map(str,cfg["seeds"])):
        doc, proof, pieces = {}, {}, []
        for b,arms in programs(out,cfg,seed).items():
            doc[b],proof[b] = {},{}
            for arm,program in arms.items():
                summary,cases,witness = score(program)
                doc[b][arm],proof[b][arm] = summary,witness
                pieces.append(cases.tobytes())
                if int(b)==cfg["primary"]:
                    for metric in ("complete","successes"):
                        matrices[arm,metric][i] = batch.paired(cases,metric)
        raw = b"".join(pieces)
        path = out/seed/"cases.gz"
        if verify or path.exists():
            require(gzip.decompress(path.read_bytes())==raw,"saved first errors changed")
        else:
            write(path,gzip.compress(raw,compresslevel=2,mtime=0))
        scores[seed],proofs[seed] = doc,proof
        if i%10 == 9 or i+1==n:
            print(f"Evaluated {i+1}/{n} seeds",flush=True)
    bind(out/"scores.json",scores,verify)
    bind(out/"products.json",proofs,verify)
    if winner:
        report,decision = assess(cfg,matrices,cells,winner)
        bind(out/"contrast.json",report,verify)
        bind(out/"decision.json",decision,verify)
        print("Primary",report["primary"]["gain"],decision,flush=True)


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
    for i,seed in enumerate(cfg["seeds"]):
        train(out/str(seed),seed,cfg,verify)
        if (i+1)%10==0 or i+1==len(cfg["seeds"]):
            print(f"Checked {i+1}/{len(cfg['seeds'])} checkpoints",flush=True)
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


def check_manifest(out):
    check(out)
    return read(out/"receipt.json")["sha256"]
