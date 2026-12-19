"""Offline paired evaluation with immutable training checkpoints."""
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from delta import campaign as previous
from functools import lru_cache
from horizon.campaign import translate
import gzip
from pathlib import Path
import platform
from time import perf_counter

import numpy as np

from challenge import domain, learn, measure
from counterpoint.export import decode, encode
from counterpoint.io import ROOT, digest, index, packed, read, save, unpack, utc, write
from pinpoint.campaign import WIDTH
from frontier.campaign import (answer as reference, bind, check, check_manifest, require)
from tools.verify_v2 import product
from . import cohort, replay, stats

CONFIG = ROOT / "configs/balance-v10.json"
FREEZE = ROOT / "configs/freeze-v10.json"


# Cache the deterministic harness response only. Each buyer is still charged
# independently and sees only its own questions and answers.
answer = lru_cache(8192)(reference)


def sources():
    files = [CONFIG, ROOT/"PROTOCOL-v10.md", ROOT/"tools/verify_v2.py",
             ROOT/"data/manifest.json", ROOT/"runs/v2/receipt.json", ROOT/"runs/v3/receipt.json",
             ROOT/"runs/v4/receipt.json", ROOT/"runs/v5/receipt.json",
             ROOT/"runs/v6/receipt.json", ROOT/"runs/v7/receipt.json", ROOT/"runs/v8/receipt.json",
             ROOT/"runs/v9/receipt.json", ROOT/"docs/v10-cohort.md"]
    for name in ("counterpoint", "challenge", "frontier", "focus", "pinpoint", "horizon", "prism", "apex", "delta", "balance"):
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


def bindings(seed, panel):
    # Only the harness draws the private binding. Reuse the V8 device
    # on each corresponding restricted schedule.
    return previous.bindings(seed,panel)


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
    for arm,record in log["arms"].items():
        path = list(map(tuple,record["order"]))
        require(len(path)==len(set(path))==2*max(cfg["budgets"]) and set(path)<=eligible,
                "invalid paid coordinate")
        require(all(q in window for q,window in zip(path,replay.windows(seed,name))),"outside window")
        require(record["labels"]==replies(path),"incorrect replies")
        counts = record["remaining"]
        require(len(counts)==len(path)+1 and counts==sorted(counts,reverse=True)
                and min(counts)>0,"invalid version space")
        for b in cfg["budgets"]:
            calls = [tuple(w) for w,_ in expected+record["labels"][:2*b]]
            costs[str(b)][arm] = dict(labels=len(calls),unique=len(set(calls)),ticks=sum(map(len,calls)))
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
    encoded = {}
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
                cache_key = (tuple(key),tuple(map(tuple,table)))
                if cache_key not in encoded:
                    raw = encode(translate(table,key))
                    require(len(raw)==476<=cfg["gate"]["bytes"],"controller size")
                    encoded[cache_key] = raw
                blocks.append(encoded[cache_key])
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
    raw = b"".join(blocks)
    if verify:
        require(raw==gzip.decompress((folder/"models.bin.gz").read_bytes()), "controller bytes changed")
        require(costs==unpack(folder/"costs.json.gz"), "costs changed")
        return
    write(folder/"models.bin.gz", gzip.compress(raw,compresslevel=3,mtime=0))
    write(folder/"labels.json.gz", packed(logs))
    write(folder/"costs.json.gz", packed(costs))
    save(stamp, {"seed":seed,"time":utc(),"seconds":perf_counter()-started,"sha256":index(folder)})


def registry(out,cfg,verify):
    """Intern identical programs without merging trials or uncertainty weights."""
    tables = {}
    ids = {p:{} for p in cfg["panels"]}
    for s in map(str,cfg["seeds"]):
        programs = gzip.decompress((out/s/"models.bin.gz").read_bytes())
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


def select(out,cfg,groups,ids,tables,verify):
    batch = cohort.Batch(groups)
    choices,validation = {},{}
    @lru_cache(None)
    def count(i):
        validation[str(i)] = batch.score(decode(tables[i]))[0]
        return validation[str(i)]
    bindings = {s:digest(out/s/"checkpoint.json") for s in map(str,cfg["seeds"])}
    for name,panel in cfg["panels"].items():
        peers = panel["arms"][1:]
        scores = {s:{a:count(ids[name][s][str(cfg["primary"])][a]) for a in peers}
                  for s in bindings}
        choices[name] = measure.selection(scores,{"controls":peers})
        # The full count table is stored once per byte-identical controller.
        choices[name]["seeds"] = {s:{a:ids[name][s][str(cfg["primary"])][a]
                                     for a in peers} for s in bindings}
    choices["tables"] = validation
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
    return {p:v["winner"] for p,v in choices.items() if p in cfg["panels"]}


def public_prior(out,verify):
    # Reconstruct solely from the recorded, common setup answers.
    log = unpack(out/"labels.json.gz")["pulse"]
    labels = list(zip(*[iter(y for _,y in log["common"])]*4,strict=True))
    sig = tuple(row[:3] for row in labels)
    actions = tuple((a,b,x) for a,b,_,x in labels)
    world = replay.space(sig)
    receipt = replay.rehearsal(world,sig,actions)[1]
    require(receipt["distinct"]==receipt["pairs"]*2,"repeated rehearsal word")
    bind(out.parent/"practice.json",receipt,verify)
    leader = replay.roles(world,sig)[replay.PORTS]
    table = world.compile(leader.bit_length()-1,sig,actions)
    return {w for pair in replay.practice.practice(table) for w in pair}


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
    if split=="locked":
        require(not any(bytes(w) in past for row in rows if row["cell"] in cohort.PRIMARY
                        for w in cohort.segments(row)),"job overlaps a previous split")
    past.update(words)
    bind(record,audit,verify)
    return rows


def previous_words():
    result = previous.previous_words()
    root = ROOT/"runs/v9"
    hashes = read(root/"receipt.json")["sha256"]
    for name in ("development","validation","locked"):
        path = root/(name+".json.gz")
        require(digest(path)==hashes[path.name], "changed V9 evaluation inputs")
        result.update(bytes(w) for g in unpack(path) for w in g["words"])
    return result


def assess(cfg,name,winner,ids,flags,proofs,cells,scores_by_cell,families):
    g = cfg["gate"]
    report,gates = {},{}
    exact = np.array([p["witness"]==[] for p in proofs],np.int8)
    for b in map(str,cfg["focal"]):
        report[b],gates[b] = {},{}
        def panel(arm):
            idx = [rows[b][arm] for rows in ids.values()]
            return np.asarray(idx),exact[idx]
        target,absolute = panel("targeted")
        for peer in cfg["panels"][name]["arms"][1:]:
            scores,correct = panel(peer)
            comparison = stats.compare(flags,target,scores,cells,cfg["bootstrap"],
                                       cfg["bootstrap_seed"],families,scores_by_cell)
            delta = absolute - correct
            counts = dict(wins=int((delta>0).sum()),ties=int((delta==0).sum()),losses=int((delta<0).sum()))
            report[b][peer] = dict(comparison,candidate="targeted",comparator=peer,
                                   metric="complete",exact_counts=counts)
            gates[b][peer] = stats.gate(comparison,families)
        print("Compared",name,b,flush=True)
    def passes(r):
        return (r["gain"]+1e-12 >= g["gain"] and r["ci95"][0]>0 and
                r["targeted"]+1e-12 >= g["absolute"] and
                min(r["by_cell"][c] for c in ("id","unknown"))+1e-12 >= -g["loss"])
    tests = {key:all(row["local"][key] for row in gates.values())
             for key in ("strict","consistent")}
    promoted = tests["consistent"] and all(passes(report[str(cfg["primary"])][peer])
                                            for peer in ("local","random",winner))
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
                flags[len(scores)] = np.packbits((cases[:,:,1]==255).all(1))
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
        for prefix,families in (("",cohort.PRIMARY),("replication-",cohort.REPLICATION)):
            comparisons,decisions = {},{}
            for name,winner in winners.items():
                comparisons[name],decisions[name] = assess(
                    cfg,name,winner,ids[name],flags,proofs,cells,scores,families)
            bind(out/(prefix+"contrast.json"),comparisons,verify)
            bind(out/(prefix+"decision.json"),decisions,verify)
            print(families,{p:(d["consistent"],d["strict"],d["promotion"])
                            for p,d in decisions.items()},flush=True)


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
    require({p:d["common"] for p,d in cfg["panels"].items()}==replay.COMMON and
            all(d["arms"]==list(replay.ARMS) for d in cfg["panels"].values()), "different design")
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
    with ProcessPoolExecutor(max_workers=4) as workers:
        for i,_ in enumerate(workers.map(_train_one,jobs), start=1):
            if i%128==0 or i==len(jobs):
                print(f"Checked {i}/{len(jobs)} checkpoints",flush=True)
    if not verify and perf_counter()-start > 900:
        print("Reached training time limit, resume the same command.")
        return
    ids,tables = registry(out,cfg,verify)
    past = previous_words()
    rehearsal = public_prior(out/str(cfg["seeds"][0]),verify)
    require(not past.intersection(rehearsal),"rehearsal overlaps previous campaigns")
    past.update(rehearsal)
    groups = get_groups(out,cfg,"development",verify,past)
    winner = None
    if not development:
        val = get_groups(out,cfg,"validation",verify,past)
        winner = select(out,cfg,val,ids,tables,verify)
        print("Selected",winner,flush=True)
        groups = get_groups(out,cfg,"locked",verify,past)
    del past
    evaluate(out,cfg,groups,verify,ids,tables,winner)
    require(files==sources(),"campaign source changed")
    if not verify:
        save(out/"receipt.json",{"finished":utc(),"seconds":perf_counter()-start,"sha256":index(out)})
    print("Verified" if verify else "Sealed",len(check_manifest(out)),"files in",
          round(perf_counter()-start,2),"seconds")
