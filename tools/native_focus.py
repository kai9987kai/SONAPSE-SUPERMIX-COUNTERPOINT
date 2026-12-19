"""Check V4 Targeted, Weighted and Joint tables on all histories in both wire views."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import native_frontier as v3, native_v2 as v2, parity
from .native_v2 import read, require

ARMS = ("targeted", "weighted", "joint")
BUDGETS = (4, 8)
CELLS = v3.CELLS + ("relay", "rearm", "recovery", "masked")
CHUNK = 2048  # episodes


def sealed(run):
    receipt = read(run / "receipt.json")
    files = {p.relative_to(run).as_posix(): parity.digest(p) for p in run.rglob("*")
             if p.is_file() and p.name != "receipt.json" and not p.name.endswith(".tmp")}
    require(files == receipt["sha256"], "campaign seal mismatch")
    start = read(run / "start.json")
    mode, cfg = start["mode"], start["config"]
    require(mode in ("locked", "development") and cfg["version"] == 4, "expected V4 run")
    seeds, arms, budgets = cfg["seeds"], cfg["arms"], cfg["budgets"]
    require(seeds and all(type(s) is int for s in seeds) and len(set(seeds)) == len(seeds)
            and len(set(arms)) == len(arms) and set(ARMS) <= set(arms)
            and len(set(budgets)) == len(budgets) and set(BUDGETS) <= set(budgets)
            and cfg["primary"] == 4, "invalid campaign axes")
    groups = read(run / (mode + ".json.gz"))
    cells = CELLS if mode == "locked" else CELLS[:2]
    n = cfg[mode]["n"]
    require(n and len(groups) == n * len(cells) and
            all((g["cell"], g["index"]) == (cells[i // n], i % n)
                for i, g in enumerate(groups)), "incomplete cohort or wrong order")
    return cfg, mode, groups


def collect(run, cfg, count, folder):
    """Spool only distinct selected case blocks and check all repeated programs."""
    arms, budgets = cfg["arms"], cfg["budgets"]
    indices = sorted((budgets.index(b) * len(arms) + arms.index(a), b, a)
                     for b in BUDGETS for a in ARMS)
    blocks, stride = len(budgets) * len(arms), count * 4
    selected = {}
    for seed in cfg["seeds"]:
        source = run / str(seed)
        require(read(source / "checkpoint.json")["seed"] == seed, "wrong seed binding")
        models = (source / "models.bin").read_bytes()
        require(len(models) == blocks * v3.WIDTH, "wrong model archive length")
        with gzip.open(source / "cases.gz", "rb") as archive:
            for idx, budget, arm in indices:
                table = models[idx * v3.WIDTH:(idx + 1) * v3.WIDTH]
                require(len(parity.cells(table)) == 18, "invalid V4 table")
                archive.seek(idx * stride)
                expected = archive.read(stride)
                require(len(expected) == stride, "incomplete case block")
                if table not in selected:
                    path = folder / f"cases-{len(selected)}"
                    path.write_bytes(expected)
                    selected[table] = path, []
                else:
                    require(selected[table][0].read_bytes() == expected,
                            f"inconsistent cases for identical program at {seed}/{budget}/{arm}")
                selected[table][1].append(dict(seed=seed, budget=budget, arm=arm))
            require(archive.seek(blocks * stride) == blocks * stride and not archive.read(1),
                    "wrong case archive length")
    return selected


def check_traces(table, traces, archived, events, truth, starts, ends):
    """Check on episode boundaries to bound scratch arrays independently of panel size."""
    digest = sha256()
    with traces[0].open("rb") as canonical, traces[1].open("rb") as rendered, archived.open("rb") as cases:
        for i in range(0, len(ends), CHUNK):
            j = min(i + CHUNK, len(ends))
            lo, hi = starts[i] - 1, ends[j - 1]
            raw = canonical.read(2 * (hi - lo))
            records = cases.read(2 * (j - i))
            require(len(records) == 2 * (j - i), "short case archive")
            try:
                # Each chunk starts with RESET, which the CPT1 reader validates
                # as state zero and WAIT for every possible preceding state.
                v3.compare(raw, table, events[lo:hi], truth[lo:hi],
                           starts[i:j] - lo, ends[i:j] - lo, records)
            except ValueError as exc:
                raise ValueError(f"chunk starting at tick {lo}, episode {i}: {exc}") from exc
            other = rendered.read(len(raw))
            if raw != other:
                k = next((z // 2 for z, (a, b) in enumerate(zip(raw, other)) if a != b),
                         len(other) // 2)
                raise ValueError(f"R1 mismatch at tick {lo+k}")
            digest.update(raw)
        require(not (canonical.read(1) or rendered.read(1) or cases.read(1)), "trailing data")
    return digest.hexdigest()


def check(run, native, workers=2):
    require(workers in (1, 2), "choose one or two workers")
    cfg, mode, groups = sealed(run)
    build, exe, lookup, permutation = v3.verify_build(native)
    canonical, raw = v2.streams(groups, permutation)
    counts = Counter(g["cell"] for g in groups)
    lengths = np.array([len(w) for g in groups for w in g["words"]])
    count = len(groups)
    del groups
    require(lengths.min() >= 1 and lengths.max() <= 127, "unsupported history length")
    ends = np.cumsum(lengths + 1)
    starts = ends - lengths
    reference = parity.cells((run / "reference.cpt").read_bytes())
    require(len(reference) == 18 and ends[-1] == len(canonical) == len(raw), "bad stream")
    events = np.frombuffer(canonical, dtype=np.uint8)
    truth = np.frombuffer(parity.reference(reference, canonical)[1::2], dtype=np.uint8)
    views = {"canonical": sha256(canonical).hexdigest(), "r1": sha256(raw).hexdigest()}

    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "canonical").write_bytes(canonical)
        (folder / "r1").write_bytes(raw)
        del raw
        programs = collect(run, cfg, count, folder)

        def execute(table):
            archived, aliases = programs[table]
            with TemporaryDirectory(dir=folder) as scratch:
                path = Path(scratch) / "table.cpt"
                path.write_bytes(table)
                traces = Path(scratch) / "canonical.bin", Path(scratch) / "r1.bin"
                parity.invoke([exe, path, folder / "canonical", traces[0], "-"])
                parity.invoke([exe, path, folder / "r1", traces[1], lookup])
                try:
                    digest = check_traces(table, traces, archived, events, truth, starts, ends)
                except ValueError as exc:
                    raise ValueError(f"{aliases[0]} {exc}") from exc
            return sha256(table).hexdigest(), dict(aliases=aliases, trace=digest,
                                                  cases=parity.digest(archived))

        with ThreadPoolExecutor(max_workers=workers) as pool:
            controllers = dict(pool.map(execute, programs))
    executions = len(views) * len(programs)
    return {
        "format": "counterpoint-focus-archive-parity-v4", "mode": mode,
        "receipt": parity.digest(run / "receipt.json"), "archive": parity.digest(run / (mode + ".json.gz")),
        "build_receipt": parity.digest(native / "parity.json"), "binary": parity.digest(exe),
        "target": build["compiler"]["target"], "r1_lookup": parity.digest(lookup),
        "checker": parity.digest(Path(__file__)), "streams": parity.digest(Path(v2.__file__)),
        "comparator": parity.digest(Path(v3.__file__)), "budgets": list(BUDGETS),
        "seeds": cfg["seeds"], "arms": list(ARMS), "groups": count, "by_cell": counts,
        "episodes": len(lengths), "extra_resets": len(lengths), "ticks_per_view": len(events),
        "views": views, "registered_models": len(cfg["seeds"]) * len(ARMS) * len(BUDGETS),
        "distinct_programs": len(programs), "executions": executions,
        "exact_ticks": executions * len(events), "exact_trace": True, "exact_cases": True,
        "controllers": controllers,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("run", "native", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    output, run, native = args.out.resolve(), args.run.resolve(), args.native.resolve()
    require(output.suffix == ".json" and not any(output.is_relative_to(p) for p in (run, native)),
            "choose a separate JSON outside the input directories")
    result = check(run, native, args.workers)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        require(read(output) == result, "existing output differs, choose a fresh file")
    else:
        with output.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, indent=2)
            f.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("controllers", "seeds")}))
