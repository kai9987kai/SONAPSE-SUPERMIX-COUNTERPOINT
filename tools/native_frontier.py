"""Check sealed V3 primary models on both wire views using an existing C99 build."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import native_v2, parity
from .native_v2 import ARMS, read, require

WIDTH = 8 + 18 * 13 * 2
CELLS = native_v2.CELLS + ("cascade",)


def verify_build(native):
    build = read(native / "parity.json")
    exe, lookup = native / ("controller" + parity.SUFFIX), native / "lookup.bin"
    require(build["format"] == "counterpoint-parity-v1" and build["total_states"] == 18
            and "-DCP_CAPACITY=18" in build["compiler"]["flags"], "need the 18-state C99 build")
    for path in (parity.SOURCE, parity.MANIFEST, Path(parity.__file__).resolve()):
        key = path.relative_to(parity.ROOT).as_posix()
        require(build["source_sha256"][key] == parity.digest(path), f"changed source {key}")
    for path in (exe, lookup, native / "controller.cpt"):
        require(build["sha256"][path.name] == parity.digest(path), f"changed {path.name}")
    fixture = (native / "controller.cpt").read_bytes()
    require(len(parity.cells(fixture)) == 18 and sha256(fixture).hexdigest() ==
            build["controller_sha256"], "bad build fixture")
    permutation = read(parity.MANIFEST)["permutations"][1]
    require(sorted(permutation) == list(range(13)) and
            lookup.read_bytes() == bytes(permutation.index(x // 4) for x in range(52)),
            "bad R1 decoder")
    return build, exe, lookup, permutation


def sealed(run):
    receipt = read(run / "receipt.json")
    files = {p.relative_to(run).as_posix(): parity.digest(p) for p in run.rglob("*")
             if p.is_file() and p.name != "receipt.json" and not p.name.endswith(".tmp")}
    require(files == receipt["sha256"], "campaign seal mismatch")
    start = read(run / "start.json")
    mode, cfg = start["mode"], start["config"]
    require(mode in ("locked", "development") and cfg["version"] == 3, "expected V3 run")
    seeds, arms, budgets = cfg["seeds"], cfg["arms"], cfg["budgets"]
    require(seeds and all(type(s) is int for s in seeds) and len(set(seeds)) == len(seeds)
            and len(set(arms)) == len(arms) and set(ARMS) <= set(arms)
            and len(set(budgets)) == len(budgets) and cfg["primary"] in budgets,
            "invalid campaign axes")
    groups = read(run / (mode + ".json.gz"))
    cells = CELLS if mode == "locked" else CELLS[:2]
    n = cfg[mode]["n"]
    require(n and len(groups) == n * len(cells) and
            all((g["cell"], g["index"]) == (cells[i // n], i % n)
                for i, g in enumerate(groups)), "incomplete cohort or wrong order")
    return cfg, mode, groups


def primary_records(run, cfg, count):
    """Map each distinct table byte string to exactly one record and all its aliases."""
    arms, budgets = cfg["arms"], cfg["budgets"]
    blocks = len(budgets) * len(arms)
    stride = count * 4  # two members, each with two signed bytes
    selected = {}
    for seed in cfg["seeds"]:
        folder = run / str(seed)
        require(read(folder / "checkpoint.json")["seed"] == seed, "wrong seed binding")
        models = (folder / "models.bin").read_bytes()
        cases = gzip.decompress((folder / "cases.gz").read_bytes())
        require(len(models) == blocks * WIDTH and len(cases) == blocks * stride,
                f"wrong archive length at seed {seed}")
        for arm in ARMS:
            idx = budgets.index(cfg["primary"]) * len(arms) + arms.index(arm)
            table = models[idx * WIDTH:(idx + 1) * WIDTH]
            expected = cases[idx * stride:(idx + 1) * stride]
            require(len(parity.cells(table)) == 18, "expected 18 CPT1 rows")
            record, aliases = selected.setdefault(table, (expected, []))
            require(record == expected, f"inconsistent duplicate cases at {seed}/{arm}")
            aliases.append(dict(seed=seed, arm=arm))
    return selected


def compare(trace, table, events, truth, starts, ends, archived):
    """Check every edge starting at state zero, then reconstruct the two-byte cases."""
    require(len(trace) == 2 * len(events), "wrong trace length")
    # The previous trace row supplies the entry state of each step. Checking
    # every state/action pair against the wire establishes the whole path by
    # induction. Even a wrong state with the correct action fails immediately.
    actual = np.frombuffer(trace, dtype="<u2")
    state = np.frombuffer(trace, dtype=np.uint8)[::2]
    require(state.max() < 18, "out-of-range state")
    index = np.empty_like(events)
    index[0] = 0
    np.multiply(state[:-1], 13, out=index[1:])
    index += events
    predicted = np.frombuffer(table, dtype="<u2", offset=8)[index]
    if not np.array_equal(actual, predicted):
        i = int(np.argmax(actual != predicted))
        raise ValueError(f"CPT1 mismatch at tick {i}, got {list(trace[2*i:2*i+2])}")
    require(not actual[starts-1].any(), "episode reset failed")
    actions = np.frombuffer(trace, dtype=np.uint8)[1::2]
    wrong = np.flatnonzero(actions != truth)
    # A sentinel keeps searchsorted valid even for perfect controllers.
    earliest = np.append(wrong, len(actions))[wrong.searchsorted(starts)]
    records = np.empty((len(starts), 2), dtype=np.int8)
    records[:, 0] = actions[ends-1]
    records[:, 1] = np.where(earliest < ends, earliest - starts, -1)
    if records.tobytes() != archived:
        old = np.frombuffer(archived, dtype=np.int8).reshape(-1, 2)
        i = int(np.argmax(np.any(records != old, axis=1)))
        raise ValueError(f"case mismatch at pair {i//2} member {i%2}, "
                         f"saved {old[i].tolist()}, got {records[i].tolist()}")


def check(run, native, workers=2):
    require(workers in (1, 2), "choose one or two workers")
    cfg, mode, groups = sealed(run)
    build, exe, lookup, permutation = verify_build(native)
    programs = primary_records(run, cfg, len(groups))
    canonical, raw = native_v2.streams(groups, permutation)
    lengths = np.array([len(w) for g in groups for w in g["words"]])
    require(lengths.min() >= 1 and lengths.max() <= 127, "unsupported history length")
    ends = np.cumsum(lengths + 1)
    starts = ends - lengths
    events = np.frombuffer(canonical, dtype=np.uint8)
    reference = parity.cells((run / "reference.cpt").read_bytes())
    require(len(reference) == 18 and ends[-1] == len(canonical) == len(raw), "bad stream")
    truth = np.frombuffer(parity.reference(reference, canonical), dtype=np.uint8)[1::2]

    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "canonical").write_bytes(canonical)
        (folder / "r1").write_bytes(raw)

        def execute(table):
            archived, aliases = programs[table]
            with TemporaryDirectory(dir=folder) as scratch:
                path = Path(scratch) / "table.cpt"
                path.write_bytes(table)
                trace, rendered = Path(scratch) / "canonical.bin", Path(scratch) / "r1.bin"
                try:
                    parity.invoke([exe, path, folder / "canonical", trace, "-"])
                    actual = trace.read_bytes()
                    compare(actual, table, events, truth, starts, ends, archived)
                    parity.invoke([exe, path, folder / "r1", rendered, lookup])
                    observed = rendered.read_bytes()
                    if observed != actual:
                        i = next((j//2 for j, (a, b) in enumerate(zip(actual, observed)) if a != b),
                                 min(len(actual), len(observed))//2)
                        raise ValueError(f"R1 mismatch at tick {i}")
                except ValueError as exc:
                    raise ValueError(f"{aliases[0]} {exc}") from exc
            return sha256(table).hexdigest(), dict(aliases=aliases, trace=sha256(actual).hexdigest(),
                                                  cases=sha256(archived).hexdigest())

        with ThreadPoolExecutor(max_workers=workers) as pool:
            controllers = dict(pool.map(execute, programs))
    executions = 2 * len(programs)
    return {
        "format": "counterpoint-frontier-archive-parity-v3", "mode": mode,
        "receipt": parity.digest(run / "receipt.json"), "archive": parity.digest(run / (mode + ".json.gz")),
        "build_receipt": parity.digest(native / "parity.json"), "binary": parity.digest(exe),
        "target": build["compiler"]["target"], "r1_lookup": parity.digest(lookup),
        "checker": parity.digest(Path(__file__)), "streams": parity.digest(Path(native_v2.__file__)),
        "budget": cfg["primary"], "seeds": cfg["seeds"], "arms": list(ARMS),
        "groups": len(groups), "by_cell": Counter(g["cell"] for g in groups),
        "episodes": len(lengths), "extra_resets": len(lengths), "ticks_per_view": len(events),
        "views": {"canonical": sha256(canonical).hexdigest(), "r1": sha256(raw).hexdigest()},
        "registered_models": len(cfg["seeds"]) * len(ARMS), "distinct_programs": len(programs),
        "executions": executions, "exact_ticks": executions * len(events),
        "exact_trace": True, "exact_cases": True, "controllers": controllers,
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
