"""Validate offline V10 plans against the sealed development data and all mounts."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from balance import replay
from challenge.domain import trace
from challenge.learn import probe_word
from counterpoint.export import decode, encode
from counterpoint.io import ROOT, digest, read, save, unpack
from horizon.campaign import translate
from prepared_replay import PANELS, PORTS, Plan, prepare

DEV = ROOT/"runs/v10-dev"
SAMPLE = ROOT/"examples/v10/prepared-pulse-11004.json"


def require(condition, text):
    if not condition:
        raise ValueError(text)


def recorded_setup(common):
    entries = iter(common)

    def anchor(word):
        expected, y = next(entries)
        require(list(word) == expected, "wrong trusted word")
        return y

    return anchor


def inspect(plan, arm):
    answers = []
    deployed = []
    for k in range(5):
        step = plan.step(answers)
        require(step.remaining == arm["remaining"][k], "candidate count")
        if k in (2, 4):
            require(len(step.cpt1) == 476, "missing deployment")
            deployed.append(step.cpt1)
        else:
            require(step.cpt1 is None, "premature deployment")
        if k == 4:
            require(step.coordinate is None and step.word is None, "excess question")
            break
        word, y = arm["labels"][k]
        require(list(step.coordinate) == arm["order"][k], "different coordinate")
        require(list(step.word) == word and word[step.device_tick-1] == step.coordinate[1],
                "different probe")
        answers.append(y)
    return deployed


def check_mounts(plan, seed, panel, log):
    visited = set()
    for wiring in replay.layouts(panel, list(plan.order)):
        ports = dict(zip(PORTS, wiring, strict=True))

        def device(q):
            s, e, j = q
            return trace(probe_word((s, ports.get(e, e)), j))[-1]

        # Compare against a normal V10 fit with the simulated device in the
        # loop. Only this verification harness knows the actual assignment.
        models, ledger = replay.fit(recorded_setup(log["common"]), device,
                                    seed, (1, 2), panel, ("targeted",))
        arm = ledger["arms"]["targeted"]
        y = "".join(str(v) for _, v in arm["labels"])
        visited.update(y[:j] for j in range(5))
        actual = inspect(plan, arm)
        expected = [encode(models[b]["targeted"]) for b in (1, 2)]
        require(actual == expected, "device table disagreement")
    return visited


def summary(values, unit=1):
    x = np.asarray(values)/unit
    return dict(n=len(values), min=float(x.min()), median=float(np.median(x)),
                p95=float(np.percentile(x, 95)), max=float(x.max()))


def check(sample=SAMPLE):
    frozen = read(ROOT/"configs/freeze-v10.json")["development"]
    require(digest(DEV/"receipt.json") == frozen, "wrong development archive")
    hashes = read(DEV/"receipt.json")["sha256"]

    def verified(name, loader):
        require(digest(DEV/name) == hashes[name], "modified "+name)
        return loader(DEV/name)

    header = verified("start.json", read)
    require(header["mode"] == "development", "development only")
    ids = verified("ids.json", read)
    tables = verified("tables.bin", Path.read_bytes)
    stream = sha256()
    panels = Counter()
    sizes, prep, loading, following = [], [], [], []
    first = None
    nodes = 0
    for seed in header["config"]["seeds"]:
        logs = verified(f"{seed}/labels.json.gz", unpack)
        for panel in PANELS:
            log = logs[panel]
            t = perf_counter_ns()
            raw = prepare(recorded_setup(log["common"]), seed, panel, trusted_layout=True)
            elapsed = perf_counter_ns()-t
            if first is None:
                first = dict(seed=seed, panel=panel, ms=elapsed/1e6)
            else:
                prep.append(elapsed)
            fingerprint = sha256(raw).hexdigest()
            stream.update(raw)
            sizes.append(len(raw))
            t = perf_counter_ns()
            plan = Plan(raw, fingerprint, seed, panel, trusted_layout=True)
            loading.append(perf_counter_ns()-t)
            require(plan.order == tuple(log["layout"]), "drawing mismatch")
            require(plan.setup == tuple(y for _, y in log["common"]), "setup mismatch")
            arm = log["arms"]["targeted"]
            answers = tuple(y for _, y in arm["labels"][:4])
            t = perf_counter_ns()
            for k in range(5):
                plan.step(answers[:k])
            following.append(perf_counter_ns()-t)
            actual = inspect(plan, arm)
            for b, deployed in enumerate(actual, start=1):
                idx = ids[panel][str(seed)][str(b)]["targeted"]
                require(encode(translate(decode(deployed), log["bindings"])) ==
                        tables[476*idx:476*(idx+1)], "registered controller mismatch")
            visited = check_mounts(plan, seed, panel, log)
            require(visited == set(json.loads(raw)["nodes"]), "incomplete coverage")
            nodes += len(visited)
            panels[panel] += 1
            if seed == 11004 and panel == "pulse":
                require(sample.read_bytes() == raw, "example differs from prepared plan")
        if len(sizes) % (64*len(PANELS)) == 0:
            print(len(sizes), "plans checked", flush=True)
    return dict(development_sha256=frozen, prepared_sha256=digest(ROOT/"prepared_replay.py"),
                example_sha256=digest(sample), plans_sha256=stream.hexdigest(),
                panels=dict(panels), plans=len(sizes), distinct_nodes_per_plan_sum=nodes,
                registered_purchases=4*len(sizes), registered_tables=2*len(sizes),
                possible_devices=4*len(sizes), device_tables=8*len(sizes),
                bytes=summary(sizes), first=first, warm_prepare_ms=summary(prep, 1e6),
                load_ms=summary(loading, 1e6), five_lookups_us=summary(following, 1e3))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT/"build/v10-prepared.json")
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(ROOT/"runs") or args.out.suffix != ".json":
        parser.error("choose a JSON file outside the campaign")
    save(args.out, check())
