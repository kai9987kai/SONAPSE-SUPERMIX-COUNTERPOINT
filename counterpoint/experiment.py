"""Fit once, then replay immutable artifacts on decoded byte streams."""
from time import perf_counter

from tools.verify_witness import check_candidate
from . import baselines as base, export, metrics, oracle, recurrent, refine, synthesis
from .benchmark import adapter, trace
from .io import index, read, save, utc, write


def fit(root, words, config, seed):
    checkpoint = root / "checkpoint.json"
    if checkpoint.exists():
        if read(checkpoint)["files"] != index(root, ("checkpoint.json",)):
            raise ValueError(f"seed {seed} file integrity failed")
        return
    start = perf_counter()
    student, loss = recurrent.train(words, seed, config["gru_width"], config["gru_steps"])
    for name, quant in (("gru", False), ("int8", True)):
        write(root / f"{name}.bin", recurrent.dump(student, quant))
    # Re-read teacher weights from disk. The extractor receives only label vectors.
    frozen = recurrent.load((root / "gru.bin").read_bytes())
    samples = refine.probes()
    answers = {"oracle": [trace(w)[-1] for w in samples],
               "teacher": [y[-1] for y in recurrent.predict(frozen, samples)]}
    exact, search = synthesis.solve()
    programs = {"reference": oracle.table(), "synthesis": exact}
    logs = {}
    for source, labels in answers.items():
        tables, logs[source] = refine.extract(labels, seed, config["fit_edges"], config["refit_edges"])
        for arm, rows in tables.items():
            name = ("" if source == "oracle" else "teacher_") + arm
            programs[name] = rows
            if source == "oracle" and arm != "all_edges":
                for size, reduced in refine.compress(rows).items():
                    programs[f"{name}_{size}"] = reduced
    proofs = {}
    for name, rows in programs.items():
        data = export.encode(rows)
        write(root / f"{name}.cpt", data)
        count, failure = check_candidate(export.decode(data))
        proofs[name] = {"product_visited": count, "equivalent": not failure,
                        "shortest_failure": failure, "states": len(rows)}
    if not all(proofs[x]["equivalent"] for x in ("reference", "synthesis", "all_edges")):
        raise ValueError("exact positive control failed")
    save(root / "evidence.json", {"probes": [list(w) for w in samples],
                                 "source": logs, "loss": loss, "synthesis": search,
                                 "products": proofs})
    for name, k, shuffled in (("reactive", 1, False), ("ngram", 4, False), ("shuffled", 4, True)):
        lut = base.fit_lookup(words, k, shuffled, seed)
        data = bytes([k]) + b"".join(bytes([len(w)]) + w + bytes([y]) for w, y in sorted(lut.items()))
        write(root / f"{name}.lut", data)
    save(checkpoint, {"seed": seed, "time": utc(), "seconds": perf_counter() - start,
                      "files": index(root), "long_words": len(words), "short_words": len(samples),
                      "long_ticks": sum(map(len, words)), "short_ticks": sum(map(len, samples)),
                      "batch_size": 48, "steps": config["gru_steps"]})


def predictors(root):
    pred = {"rule": lambda ws: [base.rule(w) for w in ws],
            "window4": lambda ws: [base.rolling(w) for w in ws]}
    sizes = {"rule": None, "window4": None}
    for file in sorted(root.iterdir()):
        name = file.stem
        if file.suffix == ".cpt":
            rows = export.decode(file.read_bytes())
            pred[name] = lambda ws, r=rows: [base.execute(r, w) for w in ws]
        elif file.suffix == ".lut":
            data = file.read_bytes()
            k, lut, offset = data[0], {}, 1
            while offset < len(data):
                n = data[offset]
                lut[data[offset+1:offset+1+n]] = data[offset+1+n]
                offset += n + 2
            pred[name] = lambda ws, d=lut, width=k: [base.lookup(w, d, width) for w in ws]
        elif file.suffix == ".bin":
            model = recurrent.load(file.read_bytes())
            pred[name] = lambda ws, m=model: recurrent.predict(m, ws)
        else:
            continue
        sizes[name] = file.stat().st_size
    return pred, sizes


def validate(root, groups, config):
    words = [w for g in groups for w in g.words]
    oracle_out = [trace(w) for w in words]
    result = {}
    for name in config["compare"]:
        file = root / f"{name}.cpt"
        rows = export.decode(file.read_bytes())
        outputs = [base.execute(rows, w) for w in words]
        stats, _, _ = metrics.evaluate(groups, outputs, dict(oracle=oracle_out, gru=oracle_out))
        result[name] = {"bytes": file.stat().st_size, "id": stats["id"]}
    return result


def score(root, groups, views, config):
    pred, sizes = predictors(root)
    words = views["canonical"]
    teachers = {"oracle": [trace(w) for w in words], "gru": pred["gru"](words)}
    # Equivalent decoded streams are intentionally scored once. Repeated
    # renderings and fitted adapters cannot create additional observations.
    aliases, cells, cases = {}, {}, {}
    for name, streams in views.items():
        prior = next((key for key in cells if streams == views[key]), None)
        aliases[name] = prior or name
        if prior:
            continue
        cells[name], cases[name] = {}, {}
        for method, fn in pred.items():
            results = teachers["gru"] if name == "canonical" and method == "gru" else fn(streams)
            stats, hits, records = metrics.evaluate(groups, results, teachers)
            cells[name][method] = stats
            cases[name][method] = records
            if name == "canonical":
                if method in ("rule", "synthesis", "reference", "all_edges") and results != teachers["oracle"]:
                    raise ValueError(f"failed positive control {method}")
                if method in ("window4", "reactive", "ngram", "shuffled") and any(
                        any(wins) for key, wins in hits.items() if key != "unknown"):
                    raise ValueError(f"possible input leak {method}")
    budget = {str(b): sorted(a for a, size in sizes.items() if size is not None and size <= b)
              for b in config["budgets"]}
    summary = {"bytes": sizes, "fits": budget, "aliases": aliases, "cells": cells}
    return summary, cases


def primary_hits(cases, groups, config):
    hits = {}
    labels = [[trace(w)[-1] for w in g.words] for g in groups]
    for name in [config["primary"], *config["compare"]]:
        hits[name] = {}
        for g, target, answers in zip(groups, labels, cases["canonical"][name], strict=True):
            win = [p[0] for p in answers] == target
            hits[name].setdefault(g.cell, []).append(int(win))
    return hits


def save_adapters(out):
    for r in (0, 1):
        for kind in ("known", "fit"):
            write(out / f"{kind}{r}.bin", adapter(r, kind == "fit"))
