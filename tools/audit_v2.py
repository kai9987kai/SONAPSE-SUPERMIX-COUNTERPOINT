"""Read-only v2 evidence audit. No learner, generator, neural or numerical imports."""
import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import sys

if __package__:
    from .verify_v2 import EMPTY, _advance, decode, product, verify
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from verify_v2 import EMPTY, _advance, decode, product, verify

ROOT = Path(__file__).resolve().parents[1]
FAMILIAR = ("id", "unknown")
SHIFTS = ("chain", "interrupt", "transfer")
ARMS = {"targeted", "predictive", "adaptive", "coverage", "shortest", "uniform", "original", "plain"}
ACCESS = [[], [0], [1], [2], [3], [0, 2], [0, 3], [1, 2], [1, 3]]
ACCESS += [a + [4] for a in ACCESS]
PROBES = [[9], [10], [0, 7, 9]]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)


def truth(word):
    state = EMPTY
    output = bytearray()
    for x in word:
        check(type(x) is int and 0 <= x < 13, "unknown input")
        state, y = _advance(state, x)
        output.append(y)
    return bytes(output)


def dataset(groups, n, cells, seen):
    counts, cases = Counter(), []
    for g in groups:
        cell, words, delay = g["cell"], g["words"], g["delay"]
        check(g["index"] == counts[cell] and len(words) == 2, "bad group index or size")
        counts[cell] += 1
        a, b = words
        check(delay in (8, 16, 32, 64) and a[-1] in (9, 10, 11) and
              a[-1-delay:] == b[-1-delay:] == [8]*delay + [a[-1]] and
              sum(i != j for i, j in zip(a, b, strict=True)) == 1, "pair contract")
        pair = []
        for w in words:
            y = truth(w)
            x = bytes(w)
            check(x not in seen, "duplicate episode")
            seen.add(x)
            pair.append((x, y))
        labels = sorted(t[-1] for _, t in pair)
        check(labels in ([[1, 3], [2, 3]] if cell == "unknown" else [[1, 2]]), "pair labels")
        cases.append((cell, pair))
    check(counts == {cell: n for cell in cells}, "wrong cohort sizes")
    return cases


def check_labels(ledger, budgets, seen):
    """Rebuild the common probes and paid extensions from edge IDs."""
    base = [tuple(edge) for edge in ledger["base"]]
    screen = {(i, x): j for i, x, j in ledger["screen"]}
    check(len(screen) == len(ledger["screen"]) == 54, "bad screen size")
    check(Counter(x for _, x in base) == Counter(range(9)), "bad base")
    check(Counter(x for _, x in screen) == {x: 6 for x in range(9)}, "screen balance")
    check(not set(base).intersection(screen), "duplicate base/screen")
    for i, x in base + list(screen):
        check(i in range(18) and ACCESS[i] + [x] not in ACCESS, "tree edge in pool")
    check(all(j in range(3) for j in screen.values()), "screen coordinate")
    common = [p + q for p in ACCESS for q in PROBES + [[11]]]
    common += [ACCESS[i] + [x] + q for i, x in base for q in PROBES]
    common += [ACCESS[i] + [x] + PROBES[j] for (i, x), j in screen.items()]

    def charged(words):
        check(not any(bytes(w) in seen for w in words), "test probe used in fit")
        return [[word, truth(word)[-1]] for word in words]

    check(len(common) == 153 and ledger["common"] == charged(common), "common labels")
    residual = set()
    for i, x, word, pred, actual in ledger["residual"]:
        check((i, x) not in residual and (i, x) in screen and
              word == ACCESS[i] + [x] + PROBES[screen[i, x]] and
              truth(word)[-1] == actual != pred, "invalid residual")
        residual.add((i, x))
    check(set(ledger["arms"]) == ARMS, "missing acquisition log")
    for name, data in ledger["arms"].items():
        order = list(map(tuple, data["order"]))
        check(len(order) == len(set(order)) == max(budgets) and set(order) <= screen.keys(),
              "wrong replay allowance")
        if name in ("targeted", "shortest"):
            check(set(order[:len(residual)]) <= residual, "counterexamples skipped")
        words = [ACCESS[i] + [x] + q for i, x in order
                 for j, q in enumerate(PROBES) if j != screen[i, x]]
        check(data["labels"] == charged(words), f"{name} paid labels")


def check_rows(rows, log, arm, budget):
    """A measured coordinate must survive completion even on a noisy proposal."""
    signatures = [[truth(p + q)[-1] for q in PROBES] for p in ACCESS]
    for i, p in enumerate(ACCESS):
        if p:
            check(rows[ACCESS.index(p[:-1])][p[-1]] == (i, 0), "broken access edge")
        check(all(rows[i][x] == (i, truth(p + [x])[-1]) for x in (9, 10, 11)), "query row")
        check(all(rows[i][x][1] == 0 for x in range(9)), "non-query output")
    screen = {(i, x): [j] for i, x, j in log["screen"]}
    full = log["base"] + log["arms"][arm]["order"][:budget]
    screen.update({tuple(edge): range(3) for edge in full})
    for (i, x), coords in screen.items():
        prediction = signatures[rows[i][x][0]]
        for j in coords:
            check(prediction[j] == truth(ACCESS[i] + [x] + PROBES[j])[-1],
                  "purchased coordinate discarded")


def replay(rows, cases, archived=None):
    totals = defaultdict(Counter)
    if archived is not None:
        check(len(archived) == len(cases), "wrong case count")
    for i, (cell, pair) in enumerate(cases):
        stats = totals[cell]
        record = []
        successes = complete = 0
        for word, targets in pair:
            state, first, errors = 0, -1, 0
            for tick, x in enumerate(word):
                state, out = rows[state][x]
                if out != targets[tick]:
                    errors += 1
                    if first == -1:
                        first = tick
            stats["ticks"] += len(word)
            stats["tick_correct"] += len(word) - errors
            record.append([out, first])
            successes += out == targets[-1]
            complete += first == -1
            stats["unknown_total"] += targets[-1] == 3
            stats["unknown_correct"] += targets[-1] == out == 3
            stats["false_abstain"] += targets[-1] != 3 and out == 3
        if archived is not None:
            check(archived[i] == record, f"{cell} record {i} mismatch")
        stats.update(groups=1, successes=int(successes == 2), complete=int(complete == 2),
                     correct=successes)
    return {c: dict(t) for c, t in totals.items()}


def close(actual, expected, field):
    check(len(actual) == len(expected) and all(abs(a-b) < 1e-12 for a, b in zip(actual, expected)),
          f"{field} mismatch")


def rate(counts, cells, metric):
    return mean(counts[c][metric] / counts[c]["groups"] for c in cells)


def selection(saved, validation, controls):
    totals = {arm: [sum(seed[arm][c][k] for seed in validation for c in FAMILIAR)
                    for k in ("complete", "successes")] for arm in controls}
    for arm, values in totals.items():
        n = sum(seed[arm][c]["groups"] for seed in validation for c in FAMILIAR)
        close(saved["validation"][arm], [v/n for v in values], "validation")
    winner = max(totals, key=totals.get)
    check(winner == saved["winner"], "wrong validation winner")
    return winner


def contrast(saved, scores, arm, metric, gate):
    check((saved["comparator"], saved["metric"]) == (arm, metric), "wrong contrast")
    target = [rate(row["targeted"], SHIFTS, metric) for row in scores]
    baseline = [rate(row[arm], SHIFTS, metric) for row in scores]
    effects = [a-b for a, b in zip(target, baseline)]
    cells = {c: mean(rate(row["targeted"], [c], metric) - rate(row[arm], [c], metric)
                     for row in scores) for c in FAMILIAR + SHIFTS}
    close(saved["targeted"], target, "targeted")
    close(saved["baseline"], baseline, "baseline")
    close(saved["per_seed"], effects, "paired effects")
    close([saved["gain"]], [mean(effects)], "mean paired effect")
    close([saved["by_cell"][c] for c in cells], list(cells.values()), "composition")
    close(saved["leave_one_out"], [mean(effects[:i]+effects[i+1:]) for i in range(len(scores))],
          "seed sensitivity")
    # Independent decision using the saved interval. The numerical bootstrap
    # belongs to the full campaign replay and is not recomputed here.
    tests = {"gain": mean(effects) + 1e-12 >= gate["gain"], "positive": saved["ci95"][0] > 0,
             "absolute": mean(target) + 1e-12 >= gate["absolute"],
             "id": cells["id"] + 1e-12 >= -gate["id_loss"],
             "unknown": cells["unknown"] + 1e-12 >= -gate["unknown_loss"]}
    check(saved["checks"] == tests and saved["result"] == ("pass" if all(tests.values()) else "fail"),
          "inconsistent decision")
    return mean(effects)


def audit(run):
    # Read nothing about the trial before confirming it was sealed.
    hashes = read(run / "receipt.json")["sha256"]
    files = {p.relative_to(run).as_posix(): sha256(p.read_bytes()).hexdigest()
             for p in run.rglob("*") if p.is_file() and p != run / "receipt.json"}
    check(files == hashes, "missing, extra or modified run files")
    header = read(run / "start.json")
    cfg = header["config"]
    freeze = read(ROOT / "configs/freeze-v2.json")
    check(header["mode"] == "locked" and freeze["files"] == header["files"] and
          freeze["time"] <= header["started"], "invalid registration")
    config = ROOT / "configs/challenge-v2.json"
    check(cfg == read(config) and freeze["files"]["configs/challenge-v2.json"] ==
          sha256(config.read_bytes()).hexdigest(), "configuration mismatch")
    proof = verify(read(run / "certificate.json"))
    seen = set()
    dataset(read(run / "development.json.gz"), cfg["dev"]["n"], FAMILIAR, seen)
    validation = dataset(read(run / "validation.json.gz"), cfg["validation"]["n"], FAMILIAR, seen)
    locked = dataset(read(run / "locked.json.gz"), cfg["locked"]["n"], FAMILIAR + SHIFTS, seen)
    reference = decode((run / "reference.cpt").read_bytes())
    check(product(reference) == (18, []), "invalid v2 reference")
    check(read(run / "controls.json") == {"reference": replay(reference, locked),
                                          "last8_possible_both_correct": 0}, "controls")
    scores, decision = read(run / "scores.json"), read(run / "selection.json")
    acquisition = read(run / "acquisition.json")
    check(acquisition["selection"] == hashes["selection.json"] and
          decision["validation_digest"] == hashes["validation.json.gz"] and
          header["started"] <= decision["time"] <= acquisition["time"], "selection binding")
    products = read(run / "products.json")
    check(set(scores) == set(decision["seeds"]) == set(map(str, cfg["seeds"])), "seed set")
    val, primary, programs = [], [], 0
    for s in map(str, cfg["seeds"]):
        cp = read(run / s / "checkpoint.json")
        check(decision["checkpoints"][s] == hashes[f"{s}/checkpoint.json"] and
              cp["time"] <= decision["time"] and str(cp["seed"]) == s, "training receipt")
        check(cp["sha256"] == {p.split("/", 1)[1]: h for p, h in hashes.items()
                               if p.startswith(s + "/") and p != f"{s}/checkpoint.json"},
              "model changed after selection")
        log = read(run / s / "labels.json.gz")
        check_labels(log, cfg["budgets"], seen)
        cases = read(run / f"cases-{s}.json.gz")
        check(set(scores[s]) == set(cases) == set(map(str, cfg["budgets"])), "budget set")
        for b in map(str, cfg["budgets"]):
            check(set(scores[s][b]) == set(cases[b]) == ARMS, "arm set")
            current, held = {}, {}
            for arm in sorted(ARMS):
                label = f"{s}/{b}/{arm}"
                data = (run / (label + ".cpt")).read_bytes()
                check(len(data) == 476 <= cfg["gate"]["bytes"], f"{label} size")
                rows = decode(data)
                check_rows(rows, log, arm, int(b))
                visited, failure = product(rows)
                check(products[s][b][arm] == {"visited": visited, "witness": failure},
                      f"{label} wrong product witness")
                current[arm] = replay(rows, locked, cases[b][arm])
                check(current[arm] == scores[s][b][arm], f"{label} scores")
                if int(b) == cfg["primary"] and arm in cfg["controls"]:
                    held[arm] = replay(rows, validation)
                    check(held[arm] == decision["seeds"][s][arm], f"{label} validation")
                programs += 1
            if int(b) == cfg["primary"]:
                primary.append(current)
                val.append(held)
    winner = selection(decision, val, cfg["controls"])
    contrasts = read(run / "contrast.json")
    gains = {k: contrast(contrasts[k], primary, arm, metric, cfg["gate"])
             for k, arm, metric in (("primary", "predictive", "complete"),
                                    ("strongest", winner, "complete"),
                                    ("terminal", "predictive", "successes"),
                                    ("legacy", "original", "complete"),
                                    ("uncertainty", "adaptive", "complete"))}
    return dict(files=len(hashes), states=proof["minimum_states"], locked_groups=len(locked),
                programs=programs, charged_at_primary=153 + 2*cfg["primary"], winner=winner,
                gains=gains, intervals_recomputed=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "runs/v2")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.run), indent=2))
    except (ValueError, TypeError, KeyError, IndexError, OSError) as exc:
        parser.exit(1, f"v2 audit failed: {exc}\n")
