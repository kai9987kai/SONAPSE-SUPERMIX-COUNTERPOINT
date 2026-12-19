"""Read-only v4 audit of transcripts, products, validation and paired results."""
import argparse
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

if __package__:
    from .audit_frontier import CELLS as LEGACY, SIG, check_model, questions
    from .audit_v2 import FAMILIAR, check, close, dataset, read, selection
    from .verify_v2 import decode, product
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from audit_frontier import CELLS as LEGACY, SIG, check_model, questions
    from audit_v2 import FAMILIAR, check, close, dataset, read, selection
    from verify_v2 import decode, product


ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ("relay", "rearm", "recovery", "masked")
CELLS = LEGACY + PRIMARY
ARMS = ("targeted", "weighted", "frontier", "predictive", "random", "joint", "prior", "refit",
        "matched")
FOCAL = ("1", "2", "4", "8")


def inspect(program):
    """Check wire format, anchor contract and the full reachable product."""
    rows = decode(program)
    check(len(rows) == 18, "wrong controller size")
    check_model(rows, [], 0, "controller")
    visited, witness = product(rows)
    # An observed edge coordinate describes its successor's anchor signature.
    # Later steps in a learned probe can still be wrong.
    observed = bytes(y for row in rows for state, _ in row[:9] for y in SIG[state])
    return {"visited": visited, "witness": witness}, observed


class Panel:
    """Independent expected actions and exact scores for validation and locked records."""
    def __init__(self, groups, n, cells, seen):
        pairs = dataset(groups, n, cells, seen)
        check(all(c == cells[i // n] for i, (c, _) in enumerate(pairs)), "wrong family order")
        words, traces = zip(*(item for _, twins in pairs for item in twins))
        self.cells, self.n = cells, n
        self.labels = np.array([y[-1] for y in traces], np.int8).reshape(-1, 2)
        self.lengths = np.array([len(x) for x in words]).reshape(-1, 2)
        check(self.lengths.max() <= 127, "case index exceeds storage range")
        self.lengths = self.lengths.astype(np.int8)
        self.unknown = self.labels == 3
        self.record = lru_cache(maxsize=128)(self._record)
        if cells == FAMILIAR:
            width = int(self.lengths.max())

            def pad(seq):
                data = b"".join(x.ljust(width, b"\x00") for x in seq)
                return np.frombuffer(data, np.uint8).reshape(-1, width).T.copy()

            self.x, self.y = pad(words), pad(traces)
            self.valid = np.arange(width)[:, None] < self.lengths.ravel()

    def validation(self, program):
        """Interpret one event at a time, with histories in parallel."""
        table = np.frombuffer(program, np.uint8, offset=8).reshape(-1, 2)
        state = np.zeros(self.x.shape[1], np.uint8)
        pred = np.empty_like(self.x)
        for i, events in enumerate(self.x):
            index = 13 * state + events
            state, pred[i] = table[index, 0], table[index, 1]
        wrong = (pred != self.y) & self.valid
        answers = pred[self.lengths.ravel()-1, np.arange(len(state))].reshape(-1, 2)
        first = np.where(wrong.any(axis=0), wrong.argmax(axis=0), -1).reshape(-1, 2)
        return self.summary(answers, first, wrong.sum(axis=0).reshape(-1, 2))[0]

    def _record(self, raw):
        pairs = np.frombuffer(raw, np.int8).reshape(-1, 2, 2)
        return self.summary(pairs[:, :, 0], pairs[:, :, 1])

    def summary(self, answers, first, errors=None):
        """Recover all counts except exact tick accuracy from terminal/first-error pairs."""
        correct = answers == self.labels
        check(answers.min() >= 0 and answers.max() <= 3 and first.min() >= -1 and
              (first < self.lengths).all() and not ((first == -1) & ~correct).any() and
              not ((first == self.lengths - 1) & correct).any(), "invalid case record")
        complete = (first[:, 0] == -1) & (first[:, 1] == -1)
        arrays = dict(complete=complete, successes=correct[:, 0] & correct[:, 1], correct=correct,
                      unknown_total=self.unknown, unknown_correct=self.unknown & correct,
                      false_abstain=(answers == 3) & ~self.unknown, ticks=self.lengths)
        if errors is not None:
            arrays["tick_correct"] = self.lengths - errors
        totals = {cell: {"groups": self.n} for cell in self.cells}
        for metric, array in arrays.items():
            counts = array.reshape(len(self.cells), -1).sum(axis=1, dtype=np.int32).tolist()
            for cell, count in zip(self.cells, counts):
                totals[cell][metric] = count
        return totals, complete.reshape(len(self.cells), self.n)


def archived(panel, records, scores):
    """One seed and budget. Retain per-family totals and actual paired discordances."""
    flags = []
    check(set(scores) == set(ARMS), "wrong score arm set")
    for arm, record in zip(ARMS, records, strict=True):
        totals, paired = panel.record(record.tobytes())
        check(set(scores[arm]) == set(panel.cells), f"{arm} missing score family")
        for cell, row in totals.items():
            saved = scores[arm][cell]
            check(all(saved[k] == v for k, v in row.items()), f"{arm}/{cell} wrong counts")
            check(0 <= saved["tick_correct"] <= row["ticks"], f"{arm}/{cell} tick range")
        flags.append(paired)
    passed = np.array(flags)
    primary = passed[:, -len(PRIMARY):].reshape(len(ARMS), -1)
    return (passed.sum(axis=2), (primary[0] & ~primary).sum(axis=1),
            (~primary[0] & primary).sum(axis=1))


def estimates(archive, n, reports):
    """Recompute point statistics in integer counts from archived twin outcomes."""
    check(set(reports) == set(ARMS[1:]), "wrong comparators")
    passed, only_target, only_peer = map(np.stack, zip(*archive))
    seeds, limit = len(passed), n * len(PRIMARY)
    totals = passed[:, :, -len(PRIMARY):].sum(axis=2)
    checked = {}
    for j, peer in enumerate(ARMS[1:], 1):
        row = reports[peer]
        check((row["candidate"], row["comparator"], row["metric"]) ==
              ("targeted", peer, "complete"), f"incorrect {peer} comparison")
        delta = totals[:, 0] - totals[:, j]
        changes = (passed[:, 0] - passed[:, j]).sum(axis=0) / (seeds*n)
        close(row["per_seed"], delta / limit, "per-seed gains")
        close(row["leave_one_out"], (delta.sum()-delta) / ((seeds-1)*limit), "leave-one-out")
        close([row["by_cell"][c] for c in CELLS], changes, "family gaps")
        rates = dict(targeted=float(totals[:, 0].mean()/limit),
                     baseline=float(totals[:, j].mean()/limit), gain=float(delta.mean()/limit))
        close([row[k] for k in rates], list(rates.values()), "paired means")
        counts = dict(wins=int((delta > 0).sum()), ties=int((delta == 0).sum()),
                      losses=int((delta < 0).sum()), only_targeted=int(only_target[:, j].sum()),
                      only_baseline=int(only_peer[:, j].sum()))
        check(all(row[k] == v for k, v in counts.items()), f"{peer} wins or discordances")
        for field in ("ci95", "crossed95", "seed95"):
            low, high = row[field]
            check(-1 <= low <= high <= 1, f"{peer} invalid {field}")
        checked[peer] = dict(**rates, **counts, by_cell=dict(zip(CELLS, changes.tolist())),
                             layout=row["ci95"][0], crossed=row["crossed95"][0])
    return checked


def decision(points, winner, seeds, gate, required):
    """Use the saved interval endpoints and independently counted point estimates."""
    gates = {b: {peer: (r["wins"]/seeds >= gate["win_rate"] and r["crossed"] > 0 and
                        min(r["by_cell"][c] for c in PRIMARY) > 0)
                 for peer, r in points[b].items()} for b in FOCAL}
    consistent = all(gates[str(b)][arm] for b in required for arm in ("weighted", "predictive"))
    passes = []
    for arm in {winner, "weighted", "predictive", "random"}:
        r = points["4"][arm]
        passes.append(r["targeted"] + 1e-12 >= gate["absolute"] and
                      r["gain"] + 1e-12 >= gate["gain"] and r["layout"] > 0 and
                      all(r["by_cell"][c] + 1e-12 >= -gate["loss"] for c in FAMILIAR))
    return dict(gates=gates, consistent=consistent, promotion=consistent and all(passes))


def registration(run):
    receipt = read(run / "receipt.json")
    files = {p.relative_to(run).as_posix(): sha256(p.read_bytes()).hexdigest()
             for p in run.rglob("*") if p.is_file() and p != run / "receipt.json"
             and not p.name.endswith(".tmp")}
    check(receipt["sha256"] == files, "missing, extra or modified evidence")
    start, freeze = read(run / "start.json"), read(ROOT / "configs/freeze-v4.json")
    cfg = start["config"]
    check(start["mode"] == "locked" and cfg["version"] == 4 and
          cfg == read(ROOT / "configs/focus-v4.json"), "expected registered v4 run")
    check(freeze["time"] <= start["started"] and freeze["files"] == start["files"],
          "registration mismatch")
    for path, expected in freeze["files"].items():
        check(sha256((ROOT / path).read_bytes()).hexdigest() == expected,
              f"changed registered source {path}")
    saved, acquired = read(run / "selection.json"), read(run / "acquisition.json")
    check(acquired["selection"] == files["selection.json"] and saved["time"] <= acquired["time"],
          "validation binding")
    ids = set(map(str, cfg["seeds"]))
    check(len(ids) == len(cfg["seeds"]) == 256 and cfg["primary"] == 4 and
          tuple(map(str, cfg["focal"])) == FOCAL and cfg["required"] == [4, 8] and
          cfg["locked"]["n"] == 3072 and cfg["budgets"] == [1, 2, 4, 6, 8, 12, 16, 32]
          and tuple(cfg["arms"]) == ARMS and 476 <= cfg["gate"]["bytes"], "wrong design")
    check(set(saved["seeds"]) == set(saved["checkpoints"]) == ids, "validation seed set")
    for s in ids:
        cp = read(run / s / "checkpoint.json")
        expected = {k: files[f"{s}/{k}"] for k in ("costs.json", "models.bin", "labels.json.gz")}
        check(str(cp["seed"]) == s and cp["sha256"] == expected and
              start["started"] <= cp["time"] <= saved["time"] and
              saved["checkpoints"][s] == files[f"{s}/checkpoint.json"],
              f"{s} checkpoint not bound to validation")
    return cfg, saved, len(files)


def audit(run):
    cfg, saved, files = registration(run)
    check(product(decode((run / "reference.cpt").read_bytes())) == (18, []), "bad reference")
    seen = set()
    dataset(read(run / "development.json.gz"), cfg["development"]["n"], FAMILIAR, seen)
    validation = Panel(read(run / "validation.json.gz"), cfg["validation"]["n"], FAMILIAR, seen)
    locked = Panel(read(run / "locked.json.gz"), cfg["locked"]["n"], CELLS, seen)
    scores, products = read(run / "scores.json.gz"), read(run / "products.json")
    check(set(scores) == set(products) == set(saved["seeds"]), "wrong seed set")
    inspect_once = lru_cache(None)(inspect)
    validate_once = lru_cache(None)(validation.validation)
    budgets = cfg["budgets"]
    shape = len(budgets), len(ARMS)
    cohorts = {b: [] for b in FOCAL}
    held = []
    for seed in cfg["seeds"]:
        s, folder = str(seed), run / str(seed)
        log = read(folder / "labels.json.gz")
        evidence, costs = questions(seed, log, budgets, ARMS, seen)
        check(log["arms"]["refit"] == log["arms"]["weighted"], f"{s} unequal refit transcript")
        check(costs == read(folder / "costs.json"), f"{s} incorrect charges")
        models = np.frombuffer((folder / "models.bin").read_bytes(), np.uint8).reshape(*shape, 476)
        raw = gzip.decompress((folder / "cases.gz").read_bytes())
        cases = np.frombuffer(raw, np.int8).reshape(*shape, len(locked.labels), 2, 2)
        check(set(scores[s]) == set(products[s]) == set(map(str, budgets)), f"{s} budget set")
        val = {}
        for i, budget in enumerate(budgets):
            b = str(budget)
            check(set(products[s][b]) == set(ARMS), f"{s}/{b} missing product")
            for j, arm in enumerate(ARMS):
                program = models[i, j].tobytes()
                proof, observed = inspect_once(program)
                check(proof == products[s][b][arm], f"{s}/{b}/{arm} wrong product")
                check(all(observed[27*r+3*e+k] == y
                          for (r, e, k), y in evidence[arm][:81+2*budget]),
                      f"{s}/{b}/{arm} discarded evidence")
                if budget == cfg["primary"] and arm != "targeted":
                    val[arm] = validate_once(program)
            if b in FOCAL:
                cohorts[b].append(archived(locked, cases[i], scores[s][b]))
        check(val == saved["seeds"][s], f"{s} validation mismatch")
        held.append(val)
    winner = selection(saved, held, ARMS[1:])
    report = read(run / "contrast.json")
    points = {b: estimates(cohorts[b], locked.n, report[b]) for b in FOCAL}
    verdict = decision(points, winner, len(held), cfg["gate"], cfg["required"])
    check(verdict == read(run / "decision.json"), "wrong v4 decision")
    return dict(files=files, seeds=len(held), locked_groups=len(locked.labels), winner=winner,
                programs=len(held)*len(budgets)*len(ARMS), distinct=inspect_once.cache_info().misses,
                validation_replays=len(held)*(len(ARMS)-1), contrasts=len(FOCAL)*(len(ARMS)-1),
                charges={str(b): 153+2*b for b in budgets}, decision=verdict,
                intervals_recomputed=False, locked_source="archived terminal and first-error pairs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v4")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.run), indent=2))
    except (ValueError, TypeError, KeyError, IndexError, OSError, EOFError) as error:
        parser.exit(1, f"v4 audit failed: {error}\n")
