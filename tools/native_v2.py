"""Replay sealed pending-edit cases using the prebuilt 18-row C99 interpreter."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import parity

ARMS = ("targeted", "predictive")
CELLS = ("id", "unknown", "chain", "interrupt", "transfer")


def read(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def streams(groups, permutation):
    canonical, raw = bytearray(), bytearray()
    for g in groups:
        a, b = g["words"]
        require(len(a) == len(b) and a[-9:] == b[-9:], "nonmatched v2 pair")
        for word in (a, b):
            require(word and all(type(x) is int and 0 <= x <= 12 for x in word), "bad event")
            # One episode boundary, followed by precisely the archived events.
            seq = bytes([12]) + bytes(word)
            canonical.extend(seq)
            # Apply identical variant noise to both members, starting at offset 1.
            raw.extend(4 * permutation[x] + 1 + (i % 2) for i, x in enumerate(seq))
    return canonical, raw


def check_cases(groups, records, trace, truth, name):
    """Check terminal predictions and first disagreement offsets against saved cases."""
    offset = 0
    for g, pair in zip(groups, records, strict=True):
        for word, case in zip(g["words"], pair, strict=True):
            require(trace[2*offset:2*offset+2] == bytes(2), "episode reset failed")
            start, offset = offset + 1, offset + 1 + len(word)
            y = trace[2*start+1:2*offset:2]
            ref = truth[2*start+1:2*offset:2]
            first = next((i for i, (a, b) in enumerate(zip(y, ref, strict=True)) if a != b), -1)
            require([y[-1], first] == case, f"{name} archived case differs at {g['cell']}/{g['index']}")
    require(2 * offset == len(trace) == len(truth), "trailing trace data")


def check(run, native):
    receipt = read(run / "receipt.json")
    files = {p.relative_to(run).as_posix(): parity.digest(p) for p in run.rglob("*")
             if p.is_file() and p.name != "receipt.json" and not p.name.endswith(".tmp")}
    require(receipt["sha256"] == files, "v2 receipt mismatch")
    header = read(run / "start.json")
    cfg = header["config"]
    seeds = cfg["seeds"]
    require(header["mode"] == "locked" and cfg["version"] == 2 and cfg["primary"] == 16 and
            len(set(seeds)) == len(seeds) == 10 and all(type(s) is int for s in seeds),
            "expected a sealed v2 ten-seed primary campaign")
    groups = read(run / "locked.json.gz")
    counts = Counter(g["cell"] for g in groups)
    require(counts == {c: cfg["locked"]["n"] for c in CELLS} and groups, "incomplete v2 archive")

    build = read(native / "parity.json")
    exe, lookup = native / ("controller" + parity.SUFFIX), native / "lookup.bin"
    for path in (parity.SOURCE, parity.MANIFEST, Path(parity.__file__).resolve()):
        key = path.relative_to(parity.ROOT).as_posix()
        require(build["source_sha256"][key] == parity.digest(path), f"changed source {key}")
    for path in (exe, lookup, native / "controller.cpt"):
        require(build["sha256"][path.name] == parity.digest(path), f"changed {path.name}")
    require(build["total_states"] == 18 and build["controller_sha256"] ==
            build["sha256"]["controller.cpt"] == files[f"{seeds[0]}/16/targeted.cpt"],
            "wrong v2 parity build")
    perm = read(parity.MANIFEST)["permutations"][1]
    require(sorted(perm) == list(range(13)) and
            lookup.read_bytes() == bytes(perm.index(x//4) for x in range(52)), "wrong R1 decoder")
    canonical, raw = streams(groups, perm)
    truth = parity.reference(parity.cells((run / "reference.cpt").read_bytes()), canonical)
    result = {
        "format": "counterpoint-v2-archive-parity", "receipt": parity.digest(run / "receipt.json"),
        "archive": files["locked.json.gz"], "binary": build["sha256"][exe.name],
        "build_receipt": parity.digest(native / "parity.json"), "checker": parity.digest(Path(__file__)),
        "r1_lookup": build["sha256"][lookup.name], "budget": 16, "seeds": seeds,
        "groups": len(groups), "by_cell": counts, "episodes": 2*len(groups),
        "extra_resets": 2*len(groups), "ticks_per_view": len(canonical),
        "views": {"canonical": sha256(canonical).hexdigest(), "r1": sha256(raw).hexdigest()},
        "controllers": {},
    }
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "canonical").write_bytes(canonical)
        (folder / "r1").write_bytes(raw)
        for seed in seeds:
            cases = read(run / f"cases-{seed}.json.gz")["16"]
            for arm in ARMS:
                name = f"{seed}/16/{arm}.cpt"
                path = run / name
                rows = parity.cells(path.read_bytes())
                require(len(rows) == 18, f"wrong state count for {name}")
                expected = parity.reference(rows, canonical)
                check_cases(groups, cases[arm], expected, truth, name)
                for view, decoder in (("canonical", "-"), ("r1", lookup)):
                    output = folder / f"{seed}-{arm}-{view}.bin"
                    parity.invoke([exe, path, folder / view, output, decoder])
                    actual = output.read_bytes()
                    if actual != expected:
                        tick = next((i//2 for i, (x, y) in enumerate(zip(actual, expected)) if x != y),
                                    min(len(actual), len(expected))//2)
                        raise ValueError(f"{name} {view} differs at tick {tick}, "
                                         f"expected {list(expected[2*tick:2*tick+2])}, "
                                         f"got {list(actual[2*tick:2*tick+2])}")
                result["controllers"][name] = {"program": files[name], "trace": sha256(expected).hexdigest()}
    executions = len(result["controllers"]) * len(result["views"])
    result.update(executions=executions, exact_ticks=executions*len(canonical), exact_trace=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("run", "native", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    output, run = args.out.resolve(), args.run.resolve()
    require(not output.is_relative_to(run) and output.suffix == ".json" and output.name != "parity.json",
            "choose a separate JSON output outside the sealed run")
    result = check(run, args.native.resolve())
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k != "controllers"}))
