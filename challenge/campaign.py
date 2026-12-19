"""Checkpointed acquisition for pending edits. Never train on evaluation streams."""
import json
import platform
import sys
from time import perf_counter

import numpy as np
from counterpoint.export import encode, decode
from counterpoint.io import ROOT, digest, index, packed, read, save, unpack, utc, write
from tools import verify_v2 as independent
from . import certificate, domain, layouts, measure, learn

CONFIG = ROOT / "configs/challenge-v2.json"
FREEZE = ROOT / "configs/freeze-v2.json"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sources():
    files = [CONFIG, ROOT / "PROTOCOL-v2.md", ROOT / "tools/verify_v2.py",
             *sorted((ROOT / "challenge").glob("*.py")), *sorted((ROOT / "counterpoint").glob("*.py"))]
    return {file.relative_to(ROOT).as_posix(): digest(file) for file in files}


def freeze(dev):
    files = sources()
    if FREEZE.exists():
        require(read(FREEZE)["files"] == files, "v2 already frozen, use a new registration")
        return
    check_seal(dev)
    header = read(dev / "start.json")
    require(header["mode"] == "development" and header["files"] == files, "run final development first")
    save(FREEZE, {"time": utc(), "dev_receipt": digest(dev / "receipt.json"), "files": files})


def check_seal(out):
    receipt = read(out / "receipt.json")
    require(receipt["sha256"] == index(out, ("receipt.json",)), "sealed run mismatch")
    return receipt


def label(word):
    return domain.trace(word)[-1]


def validate_ledger(log, seed, budgets):
    """Reconstruct the exact allowed API requests. No hidden state may cross into fitting."""
    base, pool, screen = learn.plan(seed)
    common = [p + q for p in learn.ACCESS for q in (*learn.PROBES, (11,))]
    common += [learn.probe_word(edge, j) for edge in base for j in range(3)]
    common += [learn.probe_word(edge, screen[edge]) for edge in pool]
    actual = lambda ws: [[list(w), label(w)] for w in ws]
    require(len(common) == 153 and log["common"] == actual(common), "invalid shared screen")
    require(list(map(tuple, log["base"])) == base and
            log["screen"] == [[*e, screen[e]] for e in pool], "invalid proposal order")
    require(set(log["arms"]) == set(learn.ARMS), "missing arm")
    for arm in log["arms"].values():
        order = list(map(tuple, arm["order"]))
        require(len(order) == len(set(order)) == max(budgets) and set(order) <= set(pool),
                "replayed unregistered edges")
        extra = [learn.probe_word(edge, j) for edge in order for j in range(3) if j != screen[edge]]
        require(arm["labels"] == actual(extra), "wrong replay labels")


def train(folder, seed, cfg):
    check = folder / "checkpoint.json"
    if check.exists():
        require(read(check)["sha256"] == index(folder, ("checkpoint.json",)), "changed checkpoint")
        return
    started = perf_counter()
    tables, queries = learn.learn(label, seed, cfg["budgets"])
    validate_ledger(queries, seed, cfg["budgets"])
    write(folder / "labels.json.gz", packed(queries))
    for b, arms in tables.items():
        for name, rows in arms.items():
            data = encode(rows)
            require(len(data) == 476 <= cfg["gate"]["bytes"], "byte cap exceeded")
            write(folder / str(b) / f"{name}.cpt", data)
    save(check, {"seed":seed, "time":utc(), "elapsed":perf_counter()-started, "sha256":index(folder)})


def get_groups(out, split, cfg, verify=False):
    setting = cfg["dev" if split == "development" else split]
    path, record = out / f"{split}.json.gz", out / f"{split}-audit.json"
    if not path.exists():
        require(not verify and not record.exists(), "missing cohort")
        groups = layouts.generate(split, **setting)
        layouts.audit(groups, split, setting["n"])
        write(path, packed(groups))
    groups = unpack(path)
    audit = layouts.audit(groups, split, setting["n"])
    if verify or not record.exists():
        require(groups == layouts.generate(split, **setting), "invalid cohort reconstruction")
    if not verify and not record.exists():
        save(record, audit)
    require(read(record) == audit, "cohort audit changed")
    return groups


def disjoint(*cohorts):
    words = [tuple(w) for gs in cohorts for g in gs for w in g["words"]]
    require(len(words) == len(set(words)), "overlapping evaluation histories")
    require(min(map(len, words)) > max(map(len, learn.ACCESS)) + 4, "training overlap possible")


def evaluate_models(root, cfg, batch):
    scores, cases, products = {}, {}, {}
    for b in map(str, cfg["budgets"]):
        scores[b], cases[b], products[b] = {}, {}, {}
        for arm in learn.ARMS:
            rows = decode((root / b / f"{arm}.cpt").read_bytes())
            scores[b][arm], cases[b][arm] = batch.score(rows)
            # Diagnostics are downstream of all fitting and validation.
            count, fail = independent.product(rows)
            products[b][arm] = {"visited":count, "witness":fail}
    return scores, cases, products


def choose(out, cfg, validation):
    scores, bindings = {}, {}
    batch = measure.Batch(validation)
    for seed in map(str, cfg["seeds"]):
        bindings[seed] = digest(out / seed / "checkpoint.json")
        scores[seed] = {}
        for name in cfg["controls"]:
            path = out / seed / str(cfg["primary"]) / f"{name}.cpt"
            scores[seed][name] = batch.score(decode(path.read_bytes()))[0]
    return {**measure.selection(scores, cfg), "checkpoints":bindings,
            "validation_digest":digest(out / "validation.json.gz")}


def record(out, name, value, verify):
    path = out / name
    if path.exists() or verify:
        require(read(path) == value, f"failed to reproduce {name}")
    else:
        save(path, value)


def execute(out, config, mode, verify=False):
    start = perf_counter()
    files = sources()
    locked = mode == "locked"
    if locked:
        require(read(FREEZE)["files"] == files, "source freeze changed")
    cfg = {**config, "seeds":config["seeds"] if locked else config["seeds"][:3]}
    header = out / "start.json"
    if header.exists():
        prior = read(header)
        require((prior["config"], prior["mode"], prior["files"]) == (cfg, mode, files),
                "different code or design, refusing to mix runs")
        if (out / "receipt.json").exists():
            check_seal(out)
            if not verify:
                print("Already sealed. No new acquisition.")
                return
    else:
        require(not verify and (not out.exists() or not any(out.iterdir())), "use an empty run directory")
        save(header, {"config":cfg, "mode":mode, "files":files, "started":utc(),
                      "python":sys.version, "numpy":np.__version__, "host":platform.platform(),
                      "cpu":platform.processor(), "argv":sys.argv[1:]})
    proof = certificate.build(domain.table())
    independent.verify(proof)
    record(out, "certificate.json", proof, verify)
    ref = out / "reference.cpt"
    if verify or ref.exists():
        require(ref.read_bytes() == encode(domain.table()), "reference table mismatch")
    else:
        write(ref, encode(domain.table()))

    for seed in cfg["seeds"]:
        folder = out / str(seed)
        if verify:
            checkpoint = read(folder / "checkpoint.json")
            require(checkpoint["sha256"] == index(folder, ("checkpoint.json",)), "changed seed")
            saved = unpack(folder / "labels.json.gz")
            validate_ledger(saved, seed, cfg["budgets"])
            # Replay only answers that appear in the paid transcript.
            replies = iter(saved["common"] + [q for a in learn.ARMS for q in saved["arms"][a]["labels"]])
            def recorded(word):
                x, y = next(replies)
                require(list(word) == x, "different query")
                return y
            programs, log = learn.learn(recorded, seed, cfg["budgets"])
            require(next(replies, None) is None and json.loads(json.dumps(log)) == saved, "ledger mismatch")
            for b, arms in programs.items():
                for name, rows in arms.items():
                    require(encode(rows) == (folder / str(b) / f"{name}.cpt").read_bytes(), "fit mismatch")
        else:
            train(folder, seed, cfg)
            print(f"Checkpoint {seed}", flush=True)

    dev = get_groups(out, "development", cfg, verify)
    groups = dev
    if locked:
        val = get_groups(out, "validation", cfg, verify)
        disjoint(dev, val)
        selection = choose(out, cfg, val)
        select_file, acquisition = out / "selection.json", out / "acquisition.json"
        if not select_file.exists():
            require(not verify and not (out / "locked.json.gz").exists() and not acquisition.exists(),
                    "unbound selection")
            save(select_file, {"time":utc(), **selection})
        saved = read(select_file)
        require({k:v for k,v in saved.items() if k != "time"} == selection, "selection changed")
        if not acquisition.exists():
            require(not verify and not (out / "locked.json.gz").exists(), "unbound cases")
            save(acquisition, {"time":utc(), "selection":digest(select_file)})
        acq = read(acquisition)
        require(acq["selection"] == digest(select_file) and acq["time"] >= saved["time"],
                "invalid locked sequence")
        print("Selected", selection["winner"], flush=True)
        groups = get_groups(out, "locked", cfg, verify)
        disjoint(dev, val, groups)
    batch = measure.Batch(groups)
    controls, _ = batch.score(domain.table())
    require(all(v["complete"] == v["groups"] for v in controls.values()), "reference failed")
    # Deterministic last-k policies cannot distinguish twins when their last k
    # observations are identical and the required terminal answers differ.
    require(all((x[-8:] == y[-8:] and domain.trace(x)[-1] != domain.trace(y)[-1])
                for x, y in (g["words"] for g in groups)), "leaking final window")
    record(out, "controls.json", {"reference":controls, "last8_possible_both_correct":0}, verify)
    all_scores, products, hits = {}, {}, []
    for seed in map(str, cfg["seeds"]):
        scores, cases, witnesses = evaluate_models(out / seed, cfg, batch)
        path = out / f"cases-{seed}.json.gz"
        if path.exists() or verify:
            require(unpack(path) == cases, "case playback disagrees")
        else:
            write(path, packed(cases))
        all_scores[seed], products[seed] = scores, witnesses
        primary = cases[str(cfg["primary"])]
        hits.append({name:{metric:batch.paired(records, metric) for metric in ("complete", "successes")}
                     for name, records in primary.items()})
        print("Replayed" if verify else "Scored", seed, flush=True)
    record(out, "scores.json", all_scores, verify)
    record(out, "products.json", products, verify)
    if locked:
        contrasts = {key:measure.contrast(batch, hits, method, metric, cfg)
                     for key, method, metric in (("primary","predictive","complete"),
                                                 ("strongest",selection["winner"],"complete"),
                                                 ("terminal","predictive","successes"),
                                                 ("legacy","original","complete"),
                                                 ("uncertainty","adaptive","complete"))}
        record(out, "contrast.json", contrasts, verify)
    require(sources() == files, "source changed while running")
    if not verify:
        save(out / "receipt.json", {"finished":utc(), "seconds":perf_counter()-start,
                                    "sha256":index(out)})
    print("Verified" if verify else "Sealed", len(check_seal(out)["sha256"]), "files in",
          round(perf_counter()-start, 2), "seconds")
