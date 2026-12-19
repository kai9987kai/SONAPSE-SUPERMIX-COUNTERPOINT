"""Independent v1 terminal audit. No training, GRU execution or CI recomputation."""
import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
SHIFTS = ("interleave", "reset")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def truth(word):
    """Look backward from each query to the latest valid writes since reset."""
    out = bytearray(len(word))
    for i, event in enumerate(word):
        if event in (9, 10, 11):
            history = word[:i].rpartition(b"\x0c")[2][::-1]
            slots = (0, 1) if event == 11 else (event - 9,)
            bits = [next((x % 2 for x in history if x // 2 == s), None) for s in slots]
            out[i] = 3 if None in bits else 1 + sum(bits) % 2
    return out


def groups(run, spec, split):
    counts, result = Counter(), []
    adapters = [[(run / f"{kind}{r}.bin").read_bytes() for kind in ("known", "fit")]
                for r in range(2)]
    for cell, index, encoded, delay, _, _, noise in load(run / f"{split}.json.gz"):
        check(index == counts[cell], "group order")
        counts[cell] += 1
        words = list(map(bytes.fromhex, encoded))
        variants = bytes.fromhex(noise)
        check(set(variants) <= set(spec["decoder_test"]), "invalid variant")
        traces = [truth(w) for w in words]
        check(sorted(t[-1] for t in traces) == ([3] if cell == "unknown" else [1, 2]),
              f"bad group labels {cell}/{index}")
        for r, tables in enumerate(adapters):
            tails = set()
            for w in words:
                raw = bytes(spec["permutations"][r][x] * 4 + v
                            for x, v in zip(w, variants, strict=True))
                tails.add(raw[-delay-1:])
                for table in tables:
                    check(len(table) == 52 and bytes(table[b] for b in raw) == w, "decoder")
            check(len(tails) == 1 and delay >= 8, "raw suffix mismatch")
        result.append((cell, list(zip(words, traces))))
    check(counts == {k: v for k, v in spec["splits"][split].items() if k != "key"}, "counts")
    return result


def controller(data):
    n = data[4]
    check(data[:4] == b"CPT1" and data[5:8] == bytes([13, 0, 0])
          and 1 <= n <= 39 and len(data) == 8 + n * 26, "CPT1 header")
    for i in range(8, len(data), 2):
        check(data[i] < n and data[i+1] < 4, "CPT1 cell")
        if (i - 8) % 26 == 24:
            check(data[i:i+2] == bytes(2), "CPT1 reset")

    def replay(word, expected):
        state, first = 0, -1
        for tick, event in enumerate(word):
            offset = 8 + 26 * state + 2 * event
            state, action = data[offset], data[offset+1]
            if first == -1 and action != expected[tick]:
                first = tick
        return [action, first]
    return replay


def summarize(dataset, saved, replay=None, records=None):
    counts = defaultdict(Counter)
    if records is not None:
        check(len(records) == len(dataset), "record count")
    for i, (cell, examples) in enumerate(dataset):
        case = records[i] if records is not None else None
        if replay:
            actual = [replay(w, y) for w, y in examples]
            check(case is None or case == actual, f"CPT1 disagreement at group {i}")
            case = actual
        labels = [y[-1] for _, y in examples]
        pred = [p for p, _ in case]
        hits = sum(a == b for a, b in zip(labels, pred, strict=True))
        counts[cell].update(groups=1, successes=int(pred == labels), trials=len(labels),
                            correct=hits, abstain=pred.count(3))
    check(set(counts) == set(saved), "cell mismatch")
    for cell, row in counts.items():
        for key, value in row.items():
            check(saved[cell][key] == value, f"{cell} {key} mismatch")
    return counts


def audit(run):
    seal = load(run / "receipt.json")["sha256"]
    index = {p.relative_to(run).as_posix(): sha256(p.read_bytes()).hexdigest()
             for p in run.rglob("*") if p.is_file() and p.name != "receipt.json"
             and not p.name.endswith(".tmp")}
    check(index == seal, "broken receipt")
    identity = load(run / "start.json")["identity"]
    for rel in ("configs/protocol-v1.json", "data/manifest.json"):
        check(sha256((ROOT / rel).read_bytes()).hexdigest() == identity["files"][rel], rel)
    cfg = load(ROOT / "configs/protocol-v1.json")
    check(cfg == identity["config"], "protocol mismatch")
    spec = load(ROOT / "data/manifest.json")
    validation = [g for g in groups(run, spec, "validation") if g[0] == "id"]
    choice = load(run / "selection.json")["choice"]
    ranks = {}
    for name in cfg["compare"]:
        totals = Counter()
        eligible = True
        for seed, item in zip(cfg["seeds"], choice["by_seed"], strict=True):
            data = (run / str(seed) / f"{name}.cpt").read_bytes()
            check(len(data) == item[name]["bytes"], "validation size")
            eligible &= len(data) <= 512
            totals += summarize(validation, {"id": item[name]["id"]}, controller(data))["id"]
        if eligible:
            ranks[name] = [totals["successes"]/totals["groups"], totals["correct"]/totals["trials"]]
            for a, b in zip(ranks[name], choice["validation"][name], strict=True):
                check(abs(a - b) < 1e-12, "validation score")
    winner = max(ranks, key=ranks.get)
    contrast = load(run / "contrast.json")
    check(winner == choice["comparator"] == contrast["comparator"], "selection")
    locked = groups(run, spec, "locked")
    gains, tables = [], 0
    for i, seed in enumerate(cfg["seeds"]):
        cases = load(run / f"cases-{seed}.json.gz")["canonical"]
        score = load(run / f"score-{seed}.json")
        saved = score["cells"]["canonical"]
        check(set(cases) == set(saved), "model list")
        for tag in ("known0", "known1", "fit0", "fit1"):
            check(score["aliases"][tag] == "canonical", tag)
        models = {p.stem: controller(p.read_bytes()) for p in (run / str(seed)).glob("*.cpt")}
        check(models.keys() <= cases.keys() and {winner, cfg["primary"]} <= models.keys(), "models")
        tables += len(models)
        results = {k: summarize(locked, saved[k], models.get(k), v) for k, v in cases.items()}

        def rate(name, cell):
            row = results[name][cell]
            return row["successes"] / row["groups"]

        a, b = cfg["primary"], winner
        x, y = [mean(rate(k, c) for c in SHIFTS) for k in (a, b)]
        gains.append(x - y)
        for key, value in dict(targeted=x, baseline=y, differences=x-y,
                               id_difference=rate(a, "id")-rate(b, "id")).items():
            check(abs(contrast[key][i] - value) < 1e-12, f"{seed} {key}")
    check(abs(mean(gains) - contrast["mean_gain"]) < 1e-12, "mean gain")
    return dict(files=len(seal), cpt_replays=tables, locked_groups=len(locked),
                comparator=winner, differences=gains, mean_gain=mean(gains))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    print(json.dumps(audit(parser.parse_args().run)))
