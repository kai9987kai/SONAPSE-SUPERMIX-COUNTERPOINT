"""Restore the original V9 selection ledger in a source checkout. Uses only Python 3."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

SOURCE = Path("publication/selection-v9.json.gz")
LEDGER = Path("runs/v9/selection.json")
EXPECTED = "5fa7b7a24ed4b775e61798e47bca043446423ca1b8d4b5ca787707f808050c61"
PACKED = "576883887da432189c28d7b921f922754295811682ca55330694befa65101acc"
LENGTH = 153321088


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def restore(root):
    source, target = root / SOURCE, root / LEDGER
    if any(p.is_symlink() for p in (root / "runs", target.parent, target)):
        raise ValueError("Choose a checkout without symlinks in the target path")
    receipt = json.loads(target.with_name("receipt.json").read_bytes())
    if receipt["sha256"][target.name] != EXPECTED:
        raise ValueError("Unexpected V9 receipt")
    if target.exists():
        if target.is_file() and target.stat().st_size == LENGTH and digest(target) == EXPECTED:
            return "Already verified"
        raise ValueError("Existing V9 ledger differs. It was left untouched.")
    if digest(source) != PACKED:
        raise ValueError("Unexpected compressed V9 ledger")
    with TemporaryDirectory(dir=root) as directory:
        draft = Path(directory) / target.name
        with gzip.open(source, "rb") as stream, draft.open("xb") as dest:
            shutil.copyfileobj(stream, dest, length=1 << 20)
        if draft.stat().st_size != LENGTH or digest(draft) != EXPECTED:
            raise ValueError("The decompressed bytes do not match the V9 receipt")
        try:
            target.hardlink_to(draft)
        except FileExistsError:
            raise
        except OSError:
            # Fall back on file systems without hard links. Never replace a user file.
            with target.open("xb") as dest, draft.open("rb") as stream:
                shutil.copyfileobj(stream, dest, length=1 << 20)
    if digest(target) != EXPECTED:
        raise ValueError("The installed ledger differs from the verified bytes")
    return "Restored and verified"


if __name__ == "__main__":
    print(restore(Path(__file__).resolve().parent), LEDGER, EXPECTED)
