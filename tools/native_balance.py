"""Check all V10 controllers at budgets 1, 2, 4 and 8 using an existing C99 build."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import native_focus as v4, native_frontier as v3, native_v2 as v2, parity
from .native_v2 import read, require

PANELS = ("pulse","blackout","duplex","rotary",
          "ring","tile","paired","stress","scan","fixture","open","burst","static","shuffled","cold")
ARMS = ("targeted","local","myopic","peak","entropy","random","guarded")
BUDGETS = (1, 2, 4, 8)
CELLS = v4.CELLS + ("braid", "burst", "latch", "partial", "mirror", "vacancy", "echo", "splice",
                    "handoff", "orbit", "occlusion", "residue",
                    "crossing", "veto", "shadow", "detour",
                    "curtain", "hinge", "fuse", "phantom", "parcel", "switch", "overwrite", "blank")


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sealed(run):
    receipt = read(run / "receipt.json")
    files = {p.relative_to(run).as_posix(): digest(p) for p in run.rglob("*")
             if p.is_file() and p.name != "receipt.json" and not p.name.endswith(".tmp")}
    require(files == receipt["sha256"], "campaign seal mismatch")
    start = read(run / "start.json")
    mode, cfg = start["mode"], start["config"]
    require(mode in ("locked", "development") and cfg["version"] == 10, "expected V10 run")
    seeds, panels, budgets = cfg["seeds"], cfg["panels"], cfg["budgets"]
    require(seeds and all(type(s) is int for s in seeds) and len(set(seeds)) == len(seeds)
            and set(panels) == set(PANELS) and len(set(budgets)) == len(budgets)
            and set(BUDGETS) <= set(budgets), "invalid campaign axes")
    for panel in PANELS:
        arms = panels[panel]["arms"]
        require(len(arms) == len(set(arms)) and set(ARMS) <= set(arms),
                f"missing or repeated arm in {panel}")
    groups = read(run / (mode + ".json.gz"))
    cells = CELLS if mode == "locked" else CELLS[:2]
    n = cfg[mode]["n"]
    require(n and len(groups) == n * len(cells) and
            all((g["cell"], g["index"]) == (cells[i // n], i % n)
                for i, g in enumerate(groups)), "incomplete cohort or wrong order")
    return cfg, mode, groups


def catalog(run, cfg):
    """Reconstruct the ordered table index directly from every trained checkpoint."""
    ids = read(run / "ids.json")
    require(set(ids) == set(PANELS), "wrong panels in ID map")
    alias, index = {}, {}
    for panel in PANELS:
        require(set(ids[panel]) == set(map(str, cfg["seeds"])), "wrong seeds in ID map")
    for seed in cfg["seeds"]:
        folder = run / str(seed)
        require(read(folder / "checkpoint.json")["seed"] == seed, "wrong seed binding")
        models = gzip.decompress((folder / "models.bin.gz").read_bytes())
        offset = 0
        for panel in PANELS:
            arms = cfg["panels"][panel]["arms"]
            entries = ids[panel][str(seed)]
            require(set(entries) == set(map(str, cfg["budgets"])), "wrong budget map")
            for budget in cfg["budgets"]:
                row = entries[str(budget)]
                require(set(row) == set(arms), "wrong arms in ID map")
                for arm in arms:
                    table = models[offset:offset+v3.WIDTH]
                    offset += v3.WIDTH
                    idx = index.setdefault(table, len(index))
                    require(type(row[arm]) is int and row[arm] == idx,
                            f"bad table ID at {seed}/{panel}/{budget}/{arm}")
                    if budget in BUDGETS and arm in ARMS:
                        # All slots are bound to the checked, sealed ID map. Keep
                        # counts by setting instead of repeating 1.7M aliases.
                        counter = alias.setdefault(idx,Counter())
                        counter[f"{panel}/{budget}/{arm}"] += 1
        require(len(models) == offset, f"bad model length for seed {seed}")
    with (run / "tables.bin").open("rb") as f:
        for table in index:
            require(len(parity.cells(table)) == 18 and table == f.read(v3.WIDTH),
                    "invalid or mismatched table archive")
        require(not f.read(1), "trailing table data")
    return tuple(index), alias, len(alias), PANELS


def spool(run, folder, count, total, selected):
    """Read the gzip stream in ascending ID order, keeping selected cases on disk."""
    stride = count * 4
    paths = {}
    with gzip.open(run / "cases.gz", "rb") as archive:
        for idx in sorted(selected):
            archive.seek(idx * stride)
            records = archive.read(stride)
            require(len(records) == stride, f"short case archive at ID {idx}")
            path = folder / f"cases-{idx}"
            path.write_bytes(records)
            paths[idx] = path
        require(archive.seek(total * stride) == total * stride and not archive.read(1),
                "wrong case archive length")
    return paths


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
    records = np.empty((len(starts), 2), dtype=np.uint8)
    records[:, 0] = actions[ends-1]
    records[:, 1] = np.where(earliest < ends, earliest - starts, 255)
    if records.tobytes() != archived:
        old = np.frombuffer(archived, dtype=np.uint8).reshape(-1, 2)
        i = int(np.argmax(np.any(records != old, axis=1)))
        raise ValueError(f"case mismatch at pair {i//2} member {i%2}, "
                         f"saved {old[i].tolist()}, got {records[i].tolist()}")


def check_traces(table, traces, archived, events, truth, starts, ends):
    """Check on episode boundaries to bound scratch arrays independently of panel size."""
    digest = sha256()
    with traces[0].open("rb") as canonical, traces[1].open("rb") as rendered, archived.open("rb") as cases:
        for i in range(0, len(ends), v4.CHUNK):
            j = min(i + v4.CHUNK, len(ends))
            lo, hi = starts[i] - 1, ends[j - 1]
            raw = canonical.read(2 * (hi - lo))
            records = cases.read(2 * (j - i))
            require(len(records) == 2 * (j - i), "short case archive")
            try:
                # Each chunk starts with RESET, which the CPT1 reader validates
                # as state zero and WAIT for every possible preceding state.
                compare(raw, table, events[lo:hi], truth[lo:hi],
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
    tables, selected, requested, panels = catalog(run, cfg)
    canonical, raw = v2.streams(groups, permutation)
    counts = Counter(g["cell"] for g in groups)
    lengths = np.array([len(w) for g in groups for w in g["words"]])
    count = len(groups)
    del groups
    require(lengths.min() >= 1 and lengths.max() <= 255, "unsupported history length")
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
        paths = spool(run, folder, count, len(tables), selected)

        def execute(idx):
            table, archived = tables[idx], paths[idx]
            with TemporaryDirectory(dir=folder) as scratch:
                path = Path(scratch) / "table.cpt"
                path.write_bytes(table)
                traces = Path(scratch) / "canonical.bin", Path(scratch) / "r1.bin"
                parity.invoke([exe, path, folder / "canonical", traces[0], "-"])
                parity.invoke([exe, path, folder / "r1", traces[1], lookup])
                try:
                    trace = check_traces(table, traces, archived, events, truth, starts, ends)
                except ValueError as exc:
                    raise ValueError(f"table {idx} {exc}") from exc
            return sha256(table).hexdigest(), dict(id=idx, aliases=selected[idx],
                                                  trace=trace, cases=digest(archived))

        with ThreadPoolExecutor(max_workers=workers) as pool:
            controllers = dict(pool.map(execute, sorted(selected)))
    executions = len(views) * len(selected)
    return {
        "format": "counterpoint-balance-archive-parity-v10", "mode": mode,
        "receipt": digest(run / "receipt.json"), "aliases": digest(run/"ids.json"), "archive": digest(run / (mode + ".json.gz")),
        "build_receipt": digest(native / "parity.json"), "binary": digest(exe),
        "target": build["compiler"]["target"], "r1_lookup": digest(lookup),
        "checker": digest(Path(__file__)), "streams": digest(Path(v2.__file__)),
        "comparator": digest(Path(v3.__file__)), "chunks": digest(Path(v4.__file__)),
        "budgets": list(BUDGETS), "seeds": cfg["seeds"], "arms": list(ARMS),
        "panels": list(panels), "requested_panels": list(PANELS),
        "requested_distinct": requested,
        "groups": count, "by_cell": counts, "episodes": len(lengths),
        "extra_resets": len(lengths), "ticks_per_view": len(events), "views": views,
        "registered_models": sum(sum(v.values()) for v in selected.values()), "distinct_programs": len(selected),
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
