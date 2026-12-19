"""Sequential acquisition. A sealed directory is always read-only to the runner."""
import json
import platform
from time import perf_counter
import sys

import numpy as np
import torch

from tools.verify_witness import verify as check_proof, check_candidate
from . import experiment as exp, export, metrics
from .benchmark import ROOT, audit, decode_views
from .io import cohort, digest, index, packed, read, save, sources, unpack, utc, write


def check(value, message):
    if not value:
        raise ValueError(message)


def identity(config):
    files = sources()
    if config["mode"] == "locked":
        check(files == read(ROOT / "configs/freeze-v1.json")["files"], "source freeze mismatch")
    return {"config": config, "files": files}


def choose(out, seeds, groups, config):
    results = [exp.validate(out / str(seed), groups, config) for seed in seeds]
    return metrics.select(results, config)


def seal_check(out):
    seal = read(out / "receipt.json")
    check(seal["sha256"] == index(out, ("receipt.json",)), "receipt mismatch or unexpected artifacts")
    return seal


def run(config, out, started, argv):
    info = identity(config)
    locked = config["mode"] == "locked"
    seeds = config["seeds"]
    header = out / "start.json"
    if header.exists():
        check(read(header)["identity"] == info, "refusing to mix protocols or sources")
        if (out / "receipt.json").exists():
            seal_check(out)
            print("Already sealed. No labels acquired.", out)
            return
    else:
        check(not out.exists() or not any(out.iterdir()), "choose an empty output directory")
        save(header, {"identity": info, "started": utc(), "argv": argv,
                      "python": sys.version, "torch": str(torch.__version__),
                      "numpy": np.__version__, "os": platform.platform(),
                      "processor": platform.processor(), "threads": 1})
    check_proof(read(ROOT / "data/witness.json"))
    torch.set_num_threads(1)
    splits = {s: cohort(out, s) for s in ("train", "dev")}
    audit(splits)
    words = [w for g in splits["train"] for w in g.words]
    exp.save_adapters(out)
    for seed in seeds:
        if perf_counter() - started >= config["limits"]["seconds"]:
            raise SystemExit("Budget reached between seeds. Repeat the same command to resume.")
        try:
            exp.fit(out / str(seed), words, config, seed)
        except Exception as exc:
            save(out / f"failure-{seed}.json", {"utc": utc(), "error": str(exc)})
            raise
        print("Checkpoint", seed, flush=True)
    if locked:
        splits["validation"] = cohort(out, "validation")
        audit(splits)
        selection = choose(out, seeds, splits["validation"], config)
        path = out / "selection.json"
        # Commit scores and every fitted artifact digest before acquisition.
        binding = {str(s): digest(out / str(s) / "checkpoint.json") for s in seeds}
        if path.exists():
            prior = read(path)
            check((prior["checkpoint_sha256"], prior["choice"]) == (binding, selection),
                  "validation decision changed")
        else:
            check(not (out / "locked.json.gz").exists(), "unbound locked episodes")
            save(path, {"selected": utc(), "checkpoint_sha256": binding, "choice": selection})
        print("Frozen comparison", selection["comparator"], flush=True)
        if not (out / "acquisition.json").exists():
            save(out / "acquisition.json", {"time": utc(), "selection_sha256": digest(path)})
        check(read(out / "acquisition.json")["selection_sha256"] == digest(path), "selection mismatch")
        splits["locked"] = cohort(out, "locked")
    target = splits["locked" if locked else "dev"]
    views, decoding = decode_views(target)
    save(out / "audit.json", {"cohorts": audit(splits), "decoding": decoding})
    effects = []
    for seed in seeds:
        summary_path = out / f"score-{seed}.json"
        records_path = out / f"cases-{seed}.json.gz"
        if summary_path.exists():
            check(read(summary_path)["cases_sha256"] == digest(records_path), "case digest mismatch")
            cases = unpack(records_path)
        else:
            summary, cases = exp.score(out / str(seed), target, views, config)
            write(records_path, packed(cases))
            save(summary_path, {**summary, "cases_sha256": digest(records_path)})
        effects.append(exp.primary_hits(cases, target, config))
        print("Scored", seed, flush=True)
    if locked:
        verdict = metrics.inference(effects, selection["comparator"], config)
        if list(out.glob("failure-*.json")):
            verdict["result"] = "inconclusive"
        save(out / "contrast.json", verdict)
    check(identity(config) == info, "sources changed during run")
    seconds = perf_counter() - started
    run_bytes = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    if config["mode"] == "smoke":
        check(seconds <= config["limits"]["smoke_seconds"], "smoke time limit")
        check(run_bytes <= config["limits"]["smoke_bytes"], "smoke output limit")
    save(out / "receipt.json", {"finished": utc(), "invocation_seconds": seconds,
                                "bytes_before_seal": run_bytes, "sha256": index(out)})
    print(f"Sealed {out} in {seconds:.2f}s. {run_bytes} bytes before seal.", flush=True)


def verify(out):
    """Re-evaluate every stored episode using deserialized programs, without fitting."""
    seal = seal_check(out)
    info = read(out / "start.json")["identity"]
    config = info["config"]
    check(info == identity(config), "different source revision")
    check_proof(read(ROOT / "data/witness.json"))
    torch.set_num_threads(1)
    locked = config["mode"] == "locked"
    names = ["train", "dev"] + (["validation", "locked"] if locked else [])
    splits = {s: cohort(out, s, readonly=True) for s in names}
    target = splits[names[-1]]
    views, decoding = decode_views(target)
    check(read(out / "audit.json") == {"cohorts": audit(splits), "decoding": decoding}, "audit failed")
    if locked:
        binding = read(out / "selection.json")
        selection = choose(out, config["seeds"], splits["validation"], config)
        check(binding["choice"] == selection, "comparator mismatch")
        acq = read(out / "acquisition.json")
        check(binding["selected"] <= acq["time"] and
              acq["selection_sha256"] == digest(out / "selection.json"), "invalid acquisition record")
    effects = []
    for seed in config["seeds"]:
        root = out / str(seed)
        if locked:
            check(digest(root / "checkpoint.json") == binding["checkpoint_sha256"][str(seed)],
                  "checkpoint changed")
        check(read(root / "checkpoint.json")["files"] == index(root, ("checkpoint.json",)), "checkpoint")
        for arm, product in read(root / "evidence.json")["products"].items():
            rows = export.decode((root / f"{arm}.cpt").read_bytes())
            count, failure = check_candidate(rows)
            check(product == {"product_visited": count, "equivalent": not failure,
                              "shortest_failure": failure, "states": len(rows)}, "invalid product")
        score, cases = exp.score(root, target, views, config)
        records = out / f"cases-{seed}.json.gz"
        check(unpack(records) == cases, f"case disagreement seed {seed}")
        score["cases_sha256"] = digest(records)
        check(read(out / f"score-{seed}.json") == score, f"score disagreement seed {seed}")
        effects.append(exp.primary_hits(cases, target, config))
    if locked:
        result = metrics.inference(effects, selection["comparator"], config)
        if list(out.glob("failure-*.json")):
            result["result"] = "inconclusive"
        check(result == read(out / "contrast.json"), "contrast mismatch")
    print(json.dumps({"verified_files": len(seal["sha256"]), "seeds": config["seeds"],
                      "groups_per_seed": len(target), "mode": config["mode"]}))
