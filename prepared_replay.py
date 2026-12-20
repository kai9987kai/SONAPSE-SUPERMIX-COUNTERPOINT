"""Prepare V10's first four purchases offline and follow one actual path later.

Preparation needs NumPy and the trusted 72-answer setup. Reading an existing
plan needs only the standard library and the project's CPT1 codec and probe
vocabulary. A plan assumes the documented connector and a deterministic device.
"""
import argparse
from base64 import b64decode, b64encode
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from challenge.learn import ACCESS, PROBES, probe_word
from counterpoint.export import decode, encode

FORMAT = "counterpoint.prepared.v10"
PANELS = ("pulse", "blackout", "duplex", "rotary", "ring", "tile", "paired")
PORTS = (4, 5, 6, 8)
LIMIT = 16384


def _contract(seed, panel, trusted_layout):
    if trusted_layout is not True or type(seed) is not int or panel not in PANELS:
        raise ValueError("requires an integer seed and a trusted, supported connector and schedule")


def _label(y):
    if type(y) is not int or y not in (1, 2, 3):
        raise ValueError("terminal answers must be integers 1, 2 or 3")
    return y


def prepare(anchor, seed, panel, *, trusted_layout=False):
    """Return a JSON byte string. No device or private assignment is an input."""
    _contract(seed, panel, trusted_layout)
    from balance import replay

    words = tuple(p+q for p in ACCESS for q in (*PROBES, (11,)))
    answers = tuple(_label(anchor(w)) for w in words)
    sig = tuple(answers[i:i+3] for i in range(0, len(answers), 4))
    if len(set(sig)) != len(ACCESS):
        raise ValueError("setup does not distinguish the access histories")
    world = replay.space(sig)
    legend = replay.roles(world, sig)
    order = replay.layout(seed, panel)
    nodes, tables = {}, []
    for wiring in replay.layouts(panel, order):
        hypothesis = legend[wiring]

        def assumed(q):
            y, = [i for i, votes in enumerate(world.votes[q], 1) if hypothesis & votes]
            return y

        # Replay the public setup in the registered function. It only receives
        # a possible answer provider, just as it would receive the real one.
        setup = iter(zip(words, answers))

        def cached(w):
            expected, y = next(setup)
            if w != expected:
                raise ValueError("unexpected setup request")
            return y

        models, log = replay.fit(cached, assumed, seed, (1, 2), panel, ("targeted",))
        if next(setup, None) is not None or log["layout"] != order:
            raise ValueError("incomplete setup or different public diagram")
        arm = log["arms"]["targeted"]
        key = ""
        for k in range(5):
            model = None
            if k in (2, 4):
                raw = encode(models[k//2]["targeted"])
                if raw not in tables:
                    tables.append(raw)
                model = tables.index(raw)
            q = arm["order"][k] if k < 4 else None
            node = [q, arm["remaining"][k], model]
            if nodes.setdefault(key, node) != node:
                raise ValueError("different actions before the answers diverge")
            if q is not None:
                key += str(arm["labels"][k][1])
    obj = dict(format=FORMAT, seed=seed, panel=panel, order=order, setup=answers,
               nodes=nodes, tables=[b64encode(t).decode("ascii") for t in tables])
    data = (json.dumps(obj, separators=(",", ":"), sort_keys=True)+"\n").encode()
    if len(data) > LIMIT:
        raise ValueError("oversized plan")
    return data


@dataclass(frozen=True)
class Step:
    coordinate: tuple | None
    word: tuple | None
    device_tick: int | None
    remaining: int
    cpt1: bytes | None


class Plan:
    """Read trusted bytes with a digest retained separately at preparation."""

    def __init__(self, data, expected_sha256, seed, panel, *, trusted_layout=False):
        _contract(seed, panel, trusted_layout)
        if len(data) > LIMIT or sha256(data).hexdigest() != expected_sha256:
            raise ValueError("plan size or checksum mismatch")
        obj = json.loads(data)
        order = Random(seed+227411).sample(PORTS, 4)
        if (obj["format"], obj["seed"], obj["panel"], obj["order"]) != (FORMAT, seed, panel, order):
            raise ValueError("wrong plan version, seed, schedule or diagram")
        if len(obj["setup"]) != 72 or len(obj["tables"]) not in range(1, 9):
            raise ValueError("invalid setup or controller count")
        self.setup = tuple(map(_label, obj["setup"]))
        self.order = tuple(order)
        tables = [b64decode(s, validate=True) for s in obj["tables"]]
        for table in tables:
            if len(decode(table)) != 18:
                raise ValueError("wrong controller size")

        steps = {}
        for key, (q, remaining, idx) in obj["nodes"].items():
            if (len(key) > 4 or set(key)-set("123") or not 1 <= remaining <= 840 or
                    (idx is not None) != (len(key) in (2, 4)) or
                    (idx is not None and not 0 <= idx < len(tables)) or
                    (q is None) != (len(key) == 4)):
                raise ValueError("invalid plan node")
            coordinate, word, tick = None, None, None
            if q is not None:
                s, e, j = q
                if s not in range(18) or e not in range(9) or j not in range(3):
                    raise ValueError("invalid coordinate")
                coordinate = tuple(q)
                word = probe_word((s, e), j)
                tick = len(ACCESS[s])+1
            steps[key] = Step(coordinate, word, tick, remaining,
                              None if idx is None else tables[idx])
        if "" not in steps or any((k and k[:-1] not in steps) or
                (len(k)<4 and not any(k+y in steps for y in "123")) for k in steps):
            raise ValueError("incomplete plan")
        self._steps = steps

    def step(self, answers=()):
        """Follow a prefix of real terminal answers. device_tick is one-based."""
        if len(answers) > 4:
            raise ValueError("the early plan ends at four answers")
        key = "".join(str(_label(y)) for y in answers)
        if key not in self._steps:
            raise ValueError("answers contradict the trusted setup or diagram")
        return self._steps[key]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--panel", choices=PANELS, required=True)
    parser.add_argument("--sha256", required=True, help="digest from the trusted preparation")
    parser.add_argument("--trusted-layout", action="store_true", required=True)
    parser.add_argument("--answers", default="", help="up to four paid answers, digits 1 through 3")
    parser.add_argument("--out", type=Path, help="new CPT1 file at two or four answers")
    args = parser.parse_args()
    try:
        with args.plan.open("rb") as f:
            plan = Plan(f.read(LIMIT+1), args.sha256, args.seed, args.panel, trusted_layout=args.trusted_layout)
        step = plan.step(tuple(map(int, args.answers)))
        if args.out:
            if step.cpt1 is None:
                raise ValueError("complete a replay before exporting")
            if args.out.suffix != ".cpt" or args.out.resolve().is_relative_to(Path(__file__).resolve().parent/"runs"):
                raise ValueError("choose a new .cpt path outside the campaign archives")
            with args.out.open("xb") as out:
                out.write(step.cpt1)
        print(json.dumps(dict(seed=args.seed, panel=args.panel, order=plan.order,
                              setup_answers=len(plan.setup), paid_answers=len(args.answers),
                              next_coordinate=step.coordinate, input_word=step.word,
                              device_tick=step.device_tick, remaining=step.remaining,
                              cpt1_sha256=sha256(step.cpt1).hexdigest() if step.cpt1 else None)))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
