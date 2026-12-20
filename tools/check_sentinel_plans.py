"""Exercise the prepared reader on all development paths, without any test labels."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns

from challenge.domain import trace
from counterpoint.export import decode,encode
from counterpoint.io import ROOT,digest,read,unpack
from horizon.campaign import translate
from prepared_sentinel import PANELS,PORTS,WORKLOADS,Plan,prepare,probe_word
from sentinel import replay
import targeted_replay
from tools.check_prepared import inspect,recorded_setup,require,summary

DEV = ROOT/"runs/v11-dev"
SAMPLE = ROOT/"examples/v11/prepared-pulse-27058.json"


def check_one(raw,log,panel,seed,ids,table,method,mode,speeds):
    digest_ = sha256(raw).hexdigest()
    started = perf_counter_ns()
    plan = Plan(raw,digest_,seed,panel,workload=mode,trusted_layout=True)
    speeds["load"].append(perf_counter_ns()-started)
    require(list(plan.order)==log["layout"] and plan.setup==tuple(y for w,y in log["common"]),
            "layout or setup mismatch")
    paid = [v for w,v in log["arms"][method]["labels"][:4]]
    started = perf_counter_ns()
    for i in range(5):
        plan.step(paid[:i])
    speeds["five_steps"].append(perf_counter_ns()-started)
    for i,v in enumerate(inspect(plan,log["arms"][method])):
        idx = ids[i*len(replay.ARMS)+replay.ARMS.index(method)]
        canonical = encode(translate(decode(v),log["bindings"]))
        require(canonical==table[476*idx:476*(idx+1)],"mismatched archived program")
    visited = set()
    for wiring in replay.layouts(panel,list(plan.order)):
        key = dict(zip(PORTS,wiring,strict=True))
        def device(q):
            s,e,j = q
            return trace(probe_word((s,key.get(e,e)),j))[-1]
        models,ledger = targeted_replay.fit(recorded_setup(log["common"]),device,seed,[1,2],
                                           panel,trusted_layout=True,workload=mode)
        require(ledger["registered_arms"]=={"targeted":method},"registered label mismatch")
        arm = ledger["arms"]["targeted"]
        keypath = "".join(str(y) for word,y in arm["labels"])
        require(len(keypath)==4,"answer overrun")
        visited.update(keypath[:i] for i in range(5))
        require(inspect(plan,arm)==[encode(models[b]["targeted"]) for b in (1,2)],
                "online acquisition differs")
    require(visited==set(json.loads(raw)["paths"][mode]),"incomplete coverage")
    return len(visited)


def audit():
    lock = read(ROOT/"configs/freeze-v11.json")["development"]
    require(digest(DEV/"receipt.json")==lock,"development seal mismatch")
    files = read(DEV/"receipt.json")["sha256"]
    def checked(file,load):
        require(digest(DEV/file)==files[file],"modified pilot file")
        return load(DEV/file)
    header = checked("start.json",read)
    require(header["mode"]=="development","not the pilot")
    tables = checked("tables.bin",Path.read_bytes)
    config = header["config"]
    stride = len(replay.ARMS)*len(config["budgets"])
    widths,counts,runtime = [],Counter(),dict(prepare=[],load=[],five_steps=[])
    cumulative,nodes = sha256(),0
    for seed in config["seeds"]:
        entry = checked(f"seeds/{seed}.json.gz",unpack)
        ids = bytes.fromhex(entry["ids"])
        for p in PANELS:
            log = entry["logs"][p]
            start = perf_counter_ns()
            raw = prepare(recorded_setup(log["common"]),seed,p,trusted_layout=True)
            runtime["prepare"].append(perf_counter_ns()-start)
            if seed==27058 and p=="pulse":
                require(SAMPLE.read_bytes()==raw,"example drift")
            widths.append(len(raw))
            cumulative.update(raw)
            counts[p] += 1
            offset = stride*list(config["panels"]).index(p)
            for mode,method in WORKLOADS.items():
                nodes += check_one(raw,log,p,seed,ids[offset:offset+stride],tables,method,mode,runtime)
        if len(widths)%(64*len(PANELS))==0:
            print("Verified",len(widths),"dual-workload plans",flush=True)
    n = len(widths)
    return dict(development=lock,example=digest(SAMPLE),reader=digest(ROOT/"prepared_sentinel.py"),
                adapter=digest(ROOT/"targeted_replay.py"),sha256=cumulative.hexdigest(),
                plans=n,panels=dict(counts),workloads=list(WORKLOADS),nodes=nodes,
                recorded_tables=4*n,device_paths=8*n,possible_tables=16*n,
                bytes=summary(widths),cold_prepare_ms=runtime["prepare"][0]/1e6,
                warm_prepare_ms=summary(runtime["prepare"][1:],1e6),
                load_ms=summary(runtime["load"],1e6),five_lookups_us=summary(runtime["five_steps"],1e3))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(ROOT/"runs") or args.out.suffix!=".json" or args.out.exists():
        parser.error("choose a new JSON file outside the campaign")
    report = audit()
    args.out.parent.mkdir(exist_ok=True,parents=True)
    with args.out.open("x",encoding="utf8",newline="\n") as f:
        json.dump(report,f,indent=2)
        f.write("\n")
    print(report["device_paths"],"paths and",report["possible_tables"],"tables checked")
