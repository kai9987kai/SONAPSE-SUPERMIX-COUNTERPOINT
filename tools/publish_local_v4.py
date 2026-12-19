"""Rebuild the two offline V4 data files from a complete local campaign."""
import argparse
from base64 import b64encode
from pathlib import Path

from challenge import domain
from counterpoint.io import digest, read, unpack, write
from focus import cohort
from frontier.campaign import check, programs
from tools.publish_local_v2 import js
from tools.focus_export import archived


def bundle(run, demo):
    if demo.resolve().is_relative_to(run.resolve()):
        raise ValueError("keep generated files outside the campaign")
    check(run)
    header = read(run/"start.json")
    cfg = header["config"]
    if header["mode"] != "locked" or cfg["version"] != 4:
        raise ValueError("expected a sealed v4 test")
    meta = {key:cfg[key] for key in ("seeds","arms","budgets","primary")}
    meta["receipt"] = digest(run/"receipt.json")
    scores = unpack(run/"scores.json.gz")
    exact = {s:{b:{a:record["witness"] == [] for a,record in arms.items()}
                for b,arms in budgets.items()} for s,budgets in read(run/"products.json").items()}
    for methods in scores.values():
        for budget in methods.values():
            for arm in budget.values():
                for cell,r in arm.items():
                    arm[cell] = {k:r[k] for k in ("groups","complete","successes")}
    probes = {}
    for seed in cfg["seeds"]:
        log = unpack(run/str(seed)/"labels.json.gz")
        probes[seed] = {a:[[" ".join(domain.EVENTS[x] for x in word), domain.ACTIONS[y]]
                           for word,y in v["labels"]] for a,v in log["arms"].items()}
    report = dict(meta,cells=cohort.CELLS,exact=exact,n=cfg["locked"]["n"],scores=scores,
                  probes=probes,
                  selection=read(run/"selection.json")["winner"],contrast=read(run/"contrast.json"),
                  decision=read(run/"decision.json"))
    # Deduplicate repeated programs across all arms and seeds. Live execution
    # uses only the CPT1 bytes and never needs the held-out observations.
    tables, ids = [], {}
    def intern(raw):
        if raw not in ids:
            ids[raw] = len(tables)
            tables.append(b64encode(raw).decode("ascii"))
        return ids[raw]
    models = {seed:{b:{a:intern(raw) for a,raw in arms.items()}
                    for b,arms in programs(run,cfg,seed).items()} for seed in cfg["seeds"]}
    lab = dict(meta,version=4,events=domain.EVENTS,actions=domain.ACTIONS,models=models,
               reference=intern((run/"reference.cpt").read_bytes()),tables=tables)
    groups = unpack(run/"locked.json.gz")
    examples = {"recovery":(20003,1,"matched"), "masked":(20030,1,"matched"),
                "relay":(20003,4,"weighted")}
    lab["archived"] = {cell:archived(run,cfg,*params,cell,groups=groups)
                       for cell,params in examples.items()}
    counts = js("CP_FOCUS",report)
    payload = js("CP_MODELS_V4",lab)
    write(demo/"focus-data.js",counts)
    write(demo/"focus-models.js",payload)
    print(len(ids),"unique tables including reference,",len(counts)+len(payload),"bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=Path("runs/v4"))
    parser.add_argument("--demo",type=Path,default=Path("demo"))
    args = parser.parse_args()
    bundle(args.run,args.demo)
