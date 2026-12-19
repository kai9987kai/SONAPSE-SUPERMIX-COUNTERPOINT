"""Embed a frozen CPT1 artifact intact for the offline event viewer."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from counterpoint.events import ACTIONS, EVENTS
from counterpoint.export import decode


def embed(table: Path, out: Path) -> None:
    raw = table.read_bytes()
    decode(raw)  # Reject malformed controllers before replacing the viewer data.
    payload = {
        "file": table.name,
        "sha256": sha256(raw).hexdigest(),
        "events": EVENTS,
        "actions": ACTIONS,
        "bytes": list(raw),
    }
    out.write_text("globalThis.CPT_MODEL = " + json.dumps(payload) + ";\n",
                   encoding="utf-8", newline="\n")
    print(f"{out}  {len(raw)} bytes  sha256={payload['sha256']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "demo" / "model.js")
    args = parser.parse_args()
    embed(args.table, args.out)
