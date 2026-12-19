"""Replay archived episodes with the locally built interpreter, including renderer bytes."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from .parity import invoke, reference, cells, digest

ROOT = Path(__file__).resolve().parents[1]


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def check(run, native):
    receipt = read(run / "receipt.json")
    parity = read(native / "parity.json")
    for name in ("locked.json.gz", "11/targeted.cpt", "known0.bin", "known1.bin"):
        if digest(run / name) != receipt["sha256"][name]:
            raise ValueError(f"archived input changed: {name}")
    exe = native / ("controller.exe" if (native / "controller.exe").is_file() else "controller")
    src = run / "11/targeted.cpt"
    if digest(src) != parity["controller_sha256"] or digest(exe) != parity["sha256"][exe.name]:
        raise ValueError("wrong binary or model")
    groups = json.loads(gzip.decompress((run / "locked.json.gz").read_bytes()))
    permutations = read(ROOT / "data/manifest.json")["permutations"]
    streams = [bytearray() for _ in range(3)]
    episodes = 0
    for _, _, words, _, _, _, raw_noise in groups:
        for hexword in words:
            w = bytes([12]) + bytes.fromhex(hexword)
            noise = bytes([1]) + bytes.fromhex(raw_noise)
            streams[0].extend(w)
            for i, perm in enumerate(permutations):
                streams[i+1].extend(4 * perm[x] + n for x, n in zip(w, noise, strict=True))
            episodes += 1
    expected = reference(cells(src.read_bytes()), streams[0])
    result = {"groups": len(groups), "episodes": episodes, "extra_resets": episodes,
              "ticks_per_view": len(streams[0]), "controller": digest(src),
              "binary": digest(exe), "archive": digest(run / "locked.json.gz"),
              "trace": sha256(expected).hexdigest(), "streams": {}}
    with TemporaryDirectory() as folder:
        for i, name in enumerate(("canonical", "r0", "r1")):
            events, output = Path(folder) / "events", Path(folder) / "out"
            events.write_bytes(streams[i])
            invoke([exe, src, events, output, "-" if i == 0 else run / f"known{i-1}.bin"])
            actual = output.read_bytes()
            if actual != expected:
                tick = next((i//2 for i, pair in enumerate(zip(actual, expected))
                             if pair[0] != pair[1]), min(len(actual), len(expected)) // 2)
                raise ValueError(f"{name} diverged at {tick}")
            result["streams"][name] = digest(events)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = check(args.run.resolve(), args.native.resolve())
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(result)
