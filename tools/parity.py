"""Build a C99 interpreter and compare it with a standalone CPT1 byte reader."""

import argparse
from collections import deque
from hashlib import sha256
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "runtime/c99/controller.c"
MANIFEST = ROOT / "data/manifest.json"
SUFFIX = ".exe" if os.name == "nt" else ""


def hardware():
    if os.name == "nt":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            return {name: winreg.QueryValueEx(key, name)[0]
                    for name in ("ProcessorNameString", "Identifier")}
    return {"Identifier": platform.machine(), "processor": platform.processor()}


def compiler(name=None):
    """Prefer native code on ARM Windows even when Python itself is emulated."""
    name = name or os.environ.get("CC")
    if not name and os.name == "nt" and hardware()["Identifier"].startswith("ARM"):
        if importlib.util.find_spec("ziglang"):
            name = "zig-arm64"
    if name == "zig-arm64":
        return [sys.executable, "-m", "ziglang", "cc", "-target", "aarch64-windows-gnu"]
    for choice in ([name] if name else ["cc", "gcc", "clang"]):
        path = shutil.which(choice)
        if not path and os.name == "nt":
            path = shutil.which(choice, path=r"C:\msys64\ucrt64\bin")
        if path:
            return [path]
    raise FileNotFoundError("C99 compiler unavailable. Set CC to a GCC or Clang executable.")


def invoke(args, *, cwd=None, env=None, reject=False):
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=180)
    if reject:
        if p.returncode != 1 or not p.stderr.startswith("counterpoint: "):
            raise AssertionError(f"expected a clean rejection for {args}, got {p!r}")
    elif p.returncode:
        raise RuntimeError(f"{args} exited {p.returncode}\n{p.stderr}")
    return p.stdout.strip()


def build(directory, states, cc, timing=False):
    env = os.environ.copy()
    env["PATH"] = str(Path(cc[0]).parent) + os.pathsep + env.get("PATH", "")
    version = invoke([*cc, "--version"], env=env)
    target = invoke([*cc, "-dumpmachine"], env=env)
    name = "bench" if timing else "controller"
    exe = directory / (name + SUFFIX)
    flags = ["-std=c99", "-pedantic", "-Wall", "-Wextra", "-Werror",
             "-O2", "-s", f"-DCP_CAPACITY={states}"]
    if timing:
        flags += ["-DCP_BENCH"]
    elif "ziglang" in cc:
        flags += ["-Xclang", "-stack-usage-file", "-Xclang", "controller.su"]
    else:
        flags += ["-fstack-usage"]
    with TemporaryDirectory(dir=directory) as temp:
        # Build into a fresh directory so stale stack reports cannot be used.
        # Zig caches binaries without ancillary .su files. A unique path for
        # the requested report forces Clang to emit it on repeated builds.
        actual = [str(Path(temp) / arg) if arg == "controller.su" else arg for arg in flags]
        invoke([*cc, *actual, str(SOURCE), "-o", exe.name], cwd=temp, env=env)
        shutil.copyfile(Path(temp) / exe.name, exe)
        exe.chmod(0o755)
        frames = {}
        for report in Path(temp).glob("*.su"):
            for line in report.read_text().splitlines():
                loc, size, kind = line.split("\t")
                frames[loc.rsplit(":", 1)[-1]] = {"bytes": int(size), "kind": kind}
    details = {"version": version.splitlines()[0], "target": target, "flags": flags,
               "frames": frames, "cc": [Path(cc[0]).name, *cc[1:]]}
    if "ziglang" in cc:
        details["zig"] = invoke(cc[:3] + ["version"])
    return exe, details


def cells(data):
    """Independent CPT1 reader. No imports from the generator or exporter."""
    if (len(data) < 8 or data[:4] != b"CPT1" or data[5:8] != b"\r\0\0"
            or not 1 <= data[4] <= 39 or len(data) != 8 + data[4] * 26):
        raise ValueError("invalid controller header or length")
    rows = []
    it = iter(data[8:])
    for _ in range(data[4]):
        row = [(next(it), next(it)) for _ in range(13)]
        if row[-1] != (0, 0) or any(s >= data[4] or a >= 4 for s, a in row):
            raise ValueError("invalid controller cell")
        rows.append(row)
    return rows


def fixture(rows):
    """One reset-prefixed access word per reachable cell and renderer variant."""
    access, queue = {0: b""}, deque([0])
    while queue:
        s = queue.popleft()
        for x, (nxt, _) in enumerate(rows[s]):
            if nxt not in access:
                queue.append(nxt)
                access[nxt] = access[s] + bytes([x])
    events, noise = bytearray(), bytearray()
    for word in access.values():
        for x in range(13):
            for variant in range(4):
                events.extend(b"\x0c" + word + bytes([x]))
                noise.extend(bytes([variant]) * (len(word) + 2))
    # Also exercise sequences without frequent resets and nontrivial restores.
    for i in range(2048):
        events.append((7 * i + i // 19) % 12)
        noise.append(i % 4)
    return bytes(events), noise, len(access)


def reference(rows, events):
    state = 0
    trace = bytearray()
    for token in events:
        state, action = rows[state][token]
        trace.extend((state, action))
    return bytes(trace)


def compare(actual, expected, events, out, name):
    if actual != expected:
        tick = next((i // 2 for i, (a, b) in enumerate(zip(actual, expected))
                     if a != b), min(len(actual), len(expected)) // 2)
        evidence = {"view": name, "tick": tick, "events": list(events[:tick + 1]),
                    "expected": list(expected[2*tick:2*tick+2]),
                    "observed": list(actual[2*tick:2*tick+2])}
        (out / "mismatch.json").write_text(json.dumps(evidence) + "\n")
        raise AssertionError(f"{name} mismatch at tick {tick}")


def malformed(exe, data, folder):
    """A crash is a test failure, even if it returns a nonzero status."""
    table, stream, lut, trace, save = [folder / k for k in ("t", "e", "l", "o", "s")]
    args = [exe, table, stream, trace, lut]
    names = []

    def reject(name, *options):
        invoke([*args, *options], reject=True)
        names.append(name)

    def invalid_blobs(path, clean, changes, *options):
        for key, bad in changes.items():
            path.write_bytes(bad)
            reject(key, *options)
        path.write_bytes(clean)

    stream.write_bytes(b"\0\x09\x0c")
    lut.write_bytes(bytes(i // 4 for i in range(52)))
    corrupt = {"short_header": data[:7], "truncated": data[:-1], "extra": data + b"\0"}
    for name, i, value in [
        ("version", 3, 50), ("zero_states", 4, 0), ("too_many", 4, 40),
        ("width", 5, 12), ("initial", 6, 1), ("flags", 7, 1),
        ("next_state", 8, data[4]), ("output", 9, 4), ("reset", len(data) - 1, 2)
    ]:
        corrupt[name] = data[:i] + bytes([value]) + data[i+1:]
    invalid_blobs(table, data, corrupt)
    invalid_blobs(lut, lut.read_bytes(), {"short_lookup": bytes(51), "long_lookup": bytes(53),
                                         "bad_lookup": bytes(51) + b"\x0d"})
    invalid_blobs(stream, stream.read_bytes(), {"raw_event": b"\x34"})
    invoke([exe, table, stream, trace, "-", "--save", "1", save])
    stream.write_bytes(b"\x0d")
    invoke([exe, table, stream, trace, "-"], reject=True)
    names.append("canonical_event")
    stream.write_bytes(b"\0\x09\x0c")
    reject("overrun", "--save", "4", save)
    reject("negative_count", "--save", "-1", save)
    invoke([*args, "--save", "2", save])
    resume = ["--resume", save]
    good = save.read_bytes()
    invalid_blobs(save, good, {
        "short_save": good[:-1], "long_save": good + b"\0",
        "save_version": b"CPS2" + good[4:],
        "bad_state": good[:4] + b"\xff" + good[5:],
        "bad_cursor": good[:5] + b"\xff" * 4 + good[9:],
        "bad_checksum": good[:-1] + bytes([good[-1] ^ 1])
    }, *resume)
    invalid_blobs(stream, stream.read_bytes(), {"changed_events": bytes(3)}, *resume)
    invalid_blobs(lut, lut.read_bytes(), {"changed_lookup": bytes(52)}, *resume)
    changed = data[:9] + bytes([data[9] ^ 1]) + data[10:]
    invalid_blobs(table, data, {"changed_table": changed}, *resume)
    return names


def full_pass(args):
    """Run one live process, collecting its peak resident memory when available."""
    with subprocess.Popen(args) as proc:
        if proc.wait(timeout=30):
            raise RuntimeError(f"interpreter failed on {args}")
        if os.name != "nt" or not hasattr(proc, "_handle"):
            return None
        # The process's kernel handle is valid until Popen releases it.
        import ctypes as c
        from ctypes import wintypes as w

        class ProcessMemoryCounters(c.Structure):
            _fields_ = [("cb", w.DWORD), ("faults", w.DWORD),
                        ("peak_working_set", c.c_size_t), ("other", c.c_size_t * 7)]

        record = ProcessMemoryCounters()
        record.cb = c.sizeof(record)
        handle = w.HANDLE(int(proc._handle))
        if c.windll.psapi.GetProcessMemoryInfo(handle, c.byref(record), record.cb):
            return record.peak_working_set
    return None


def measured(exe, bench, table, stream, lookup, expected, view, out, temp):
    raw = stream.read_bytes()
    trace, part = temp / "trace", temp / "part"
    save = out / (view + ".cps")
    args = [exe, table, stream, trace, lookup]
    peak = full_pass(args)
    compare(trace.read_bytes(), expected, raw, out, view)
    # Prefer a live nonzero memory ID, followed by a non-reset input.
    ticks = [i for i in range(1, len(raw)) if expected[2*i-2] and expected[2*i] != 0]
    cut = ticks[len(ticks)//2] if ticks else len(raw) // 2
    invoke([*args, "--save", str(cut), save])
    compare(trace.read_bytes(), expected[:2*cut], raw, out, view + "_prefix")
    saved = save.read_bytes()
    if (len(saved) != 13 or saved[:4] != b"CPS1" or saved[4] != expected[2*cut-2] or
            int.from_bytes(saved[5:9], "little") != cut):
        raise AssertionError("saved cursor or memory disagrees with reference")
    invoke([exe, table, stream, part, lookup, "--resume", save])
    compare(trace.read_bytes() + part.read_bytes(), expected, raw, out, view + "_resume")
    lines = invoke([bench, *args[1:]]).splitlines()
    samples = [float(line.split()[0]) for line in lines]
    if len(samples) != 31 or not all(math.isfinite(x) and x > 0 for x in samples):
        raise AssertionError("invalid timing samples")
    return {"ticks": len(raw), "checkpoint_cursor": cut, "checkpoint_state": saved[4],
            "stream": stream.name, "lookup": "-" if lookup == "-" else lookup.name,
            "exact_trace": True, "fresh_process_resume": True, "host_peak_rss": peak,
            "batch_ns_per_event": {"p50": sorted(samples)[15], "p95": sorted(samples)[29],
                                   "samples": samples}}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def run(source, out, cc):
    start = time.monotonic()
    data = source.read_bytes()
    rows = cells(data)
    events, noise, states = fixture(rows)
    expected = reference(rows, events)
    out.mkdir(parents=True, exist_ok=True)
    table = out / "controller.cpt"
    table.write_bytes(data)
    stream = out / "events.bin"
    stream.write_bytes(events)
    (out / "trace.bin").write_bytes(expected)
    exe, build_info = build(out, len(rows), cc)
    views = {}
    with TemporaryDirectory(dir=out) as temp:
        folder = Path(temp)
        bench, _ = build(folder, len(rows), cc, timing=True)
        rejected = malformed(exe, data, folder)
        views["canonical"] = measured(exe, bench, table, stream, "-", expected,
                                      "canonical", out, folder)
        for index, perm in enumerate(json.loads(MANIFEST.read_text())["permutations"]):
            if sorted(perm) != list(range(13)):
                raise ValueError("bad renderer permutation")
            name = f"r{index}"
            lut = out / ("lookup.bin" if index == 1 else "r0.lookup.bin")
            lut.write_bytes(bytes(perm.index(i // 4) for i in range(52)))
            raw = out / (name + ".bin")
            raw.write_bytes(bytes(4 * perm[x] + n for x, n in zip(events, noise, strict=True)))
            views[name] = measured(exe, bench, table, raw, lut, expected, name, out, folder)
    frames = build_info["frames"]
    stack = (sum(v["bytes"] for v in frames.values())
             if frames and all(v["kind"] == "static" for v in frames.values()) else None)
    # Charge separately for the serialized save and live registers, even when
    # the compiler puts their local representations inside its stack frames.
    size = len(data) + 52 + 1 + 4 + 13 + stack if stack is not None else None
    executable = exe.stat().st_size
    receipt = {
        "format": "counterpoint-parity-v1", "hardware": hardware(), "os": platform.platform(),
        "python": platform.python_version(), "compiler": build_info,
        "reachable_states": states, "total_states": len(rows), "tested_cells": states * 13,
        "resets_per_view": events.count(12), "views": views, "rejected": rejected,
        "bytes": {"artifact": len(data), "header_in_artifact": 8, "adapter": 52,
                  "static_arrays": len(data) + 52, "live_state": 1, "cursor": 4,
                  "checkpoint": 13, "application_stack_estimate": stack,
                  "incremental_conservative": size, "executable": executable,
                  "standalone_one_renderer": executable + len(data) + 52,
                  "host_peak_rss": max((v["host_peak_rss"] for v in views.values()
                                        if v["host_peak_rss"] is not None), default=None),
                  "wasm": None},
        "controller_sha256": digest(table),
        "source_sha256": {str(p.relative_to(ROOT).as_posix()): digest(p)
                          for p in (SOURCE, Path(__file__).resolve(), MANIFEST)},
        "sha256": {p.name: digest(p) for p in sorted(out.iterdir())
                   if p.suffix in (".bin", ".cpt", ".cps") or p == exe},
        "wall_seconds": time.monotonic() - start,
    }
    (out / "parity.json").write_text(json.dumps(receipt, indent=2) + "\n",
                                     encoding="utf-8", newline="\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--cc", help="GCC/Clang executable or zig-arm64")
    args = parser.parse_args()
    result = run(args.table, args.out.resolve(), compiler(args.cc))
    print(json.dumps({"tested_cells": result["tested_cells"],
                      "ticks_per_view": result["views"]["canonical"]["ticks"],
                      "views": list(result["views"]), "rejections": len(result["rejected"]),
                      "target": result["compiler"]["target"], "bytes": result["bytes"]}))
