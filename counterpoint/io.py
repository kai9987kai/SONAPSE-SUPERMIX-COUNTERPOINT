"""Atomic receipts and immutable inputs for resumable local runs."""
from datetime import datetime, timezone
from hashlib import sha256
import gzip
import json
from pathlib import Path
from .benchmark import ROOT, Group, generate


def utc():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def save(path, obj):
    write(path, (json.dumps(obj, indent=2, allow_nan=False) + "\n").encode())


def packed(obj):
    raw = json.dumps(obj, separators=(",", ":"), allow_nan=False).encode()
    return gzip.compress(raw, compresslevel=5, mtime=0)


def unpack(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def index(root, skip=()):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob("*"))
            if p.is_file() and p.name not in skip and not p.name.endswith(".tmp")}


def sources():
    files = [*sorted((ROOT / "counterpoint").glob("*.py")), ROOT / "tools/verify_witness.py",
             ROOT / "PROTOCOL.md", ROOT / "data/manifest.json", ROOT / "data/witness.json",
             ROOT / "configs/protocol-v1.json"]
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in files}


def cohort(out, split, *, readonly=False):
    path = out / f"{split}.json.gz"
    binding = out / f"{split}.sha256"
    if not path.exists() and not readonly:
        if binding.exists():
            raise ValueError(f"missing committed {split} cohort")
        groups = generate(split)
        payload = [[g.cell, g.index, [w.hex() for w in g.words], g.delay, g.density,
                    g.changed, g.noise.hex()] for g in groups]
        write(path, packed(payload))
        write(binding, (digest(path) + "\n").encode())
    if binding.read_text().strip() != digest(path):
        raise ValueError(f"changed cached cohort {split}")
    decoded = [Group(c, i, tuple(map(bytes.fromhex, ws)), d, r, z, bytes.fromhex(n))
               for c, i, ws, d, r, z, n in unpack(path)]
    # Normal continuation uses the immutable cached words. An explicit
    # verification reconstructs the design to check the archived material.
    if readonly and decoded != generate(split):
        raise ValueError(f"cohort does not match frozen design {split}")
    return decoded
