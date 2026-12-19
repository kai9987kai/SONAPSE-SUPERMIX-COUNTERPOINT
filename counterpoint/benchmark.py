"""Paired stream generator. Only byte sequences cross the predictor boundary."""
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from .oracle import step

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "data/manifest.json").read_text())
PERMS = SPEC["permutations"]


@dataclass(frozen=True)
class Group:
    cell: str
    index: int
    words: tuple[bytes, ...]
    delay: int
    density: int
    changed: bool | None
    noise: bytes

    @property
    def key(self):
        return f"{self.cell}/{self.index}"


def trace(word):
    state = 0
    out = bytearray()
    for event in word:
        state, action = step(state, event)
        out.append(action)
    return bytes(out)


def _draw(key, cell, i):
    # Randomness is local to a single layout. Different renderers reuse its noise.
    rng = Random(f"CP1/{key}/{cell}/{i}")
    q = 9 + i % 3 if cell in ("id", "unknown") else 11
    band = i // 3 if cell in ("id", "unknown") else i
    delay = SPEC["delay"][band % 4]
    density = band // 4 % 3
    changed = bool(band // 12 % 2)
    flip = rng.randrange(2)
    slot = q - 9 if q != 11 else rng.randrange(2)
    other = 2 * (1 - slot) + rng.randrange(2)
    clean = cell == "unknown" or (q == 11 and cell == "id")
    # An independently drawn series of legal read-only observations between
    # writes gives many layouts without passing group identifiers to learners.
    read = rng.choices([8, 9, 10], k=18)
    tail = [8] * delay
    if not clean:
        for k in rng.sample(range(delay), round(delay * SPEC["draft_rates"][density])):
            tail[k] = rng.randrange(4, 8)
    draft = rng.randrange(4, 8)
    stale = [rng.randrange(2), rng.randrange(2, 4), 12]
    words = []
    for j in range(1 if cell == "unknown" else 2):
        write = 2 * slot + (j ^ flip)
        old = write ^ int(changed)
        if cell == "unknown":
            head = [other] + read
        elif clean:
            head = [other] + read + [write]
        elif cell == "reset":
            head = stale + [old, draft, other] + read + [write]
        else:
            head = [other] + read + [old, draft, write]
            if cell == "id" and band // 24 % 2:
                head = stale + head
        words.append(bytes(head + tail + [q]))
    noise = bytes(rng.choices(SPEC["decoder_test"], k=len(words[0])))
    return Group(cell, i, tuple(words), delay, 0 if clean else density,
                 None if clean else changed, noise)


def generate(split):
    settings = SPEC["splits"][split]
    return [_draw(settings["key"], cell, i)
            for cell, count in settings.items() if cell != "key" for i in range(count)]


def render(word, noise, renderer):
    return bytes(4 * PERMS[renderer][x] + n for x, n in zip(word, noise, strict=True))


@lru_cache(None)
def adapter(renderer, learned=False):
    codes = PERMS[renderer]
    if not learned:
        return bytes(codes.index(x // 4) for x in range(52))
    # Only labelled calibration observations are supplied to the fitter.
    observations = [(4 * code + v, event) for event, code in enumerate(codes)
                    for v in SPEC["decoder_calibration"]]
    return fit_centroids(observations)


def fit_centroids(samples):
    means = []
    for event in range(13):
        xs = [x for x, label in samples if label == event]
        means.append(sum(xs) / len(xs))
    return bytes(min(range(13), key=lambda y: abs(x - means[y])) for x in range(52))


def translate(raw, lut):
    return bytes(lut[x] for x in raw)


def decode_views(groups):
    views = {"canonical": [w for g in groups for w in g.words]}
    scores = {}
    for name, renderer, calibrated, learned in [
            ("known0", 0, 0, False), ("known1", 1, 1, False),
            ("fit0", 0, 0, True), ("fit1", 1, 1, True), ("blind1", 1, 0, True)]:
        lut = adapter(calibrated, learned)
        seq = [translate(render(w, g.noise, renderer), lut) for g in groups for w in g.words]
        hits = sum(a == b for u, v in zip(views["canonical"], seq) for a, b in zip(u, v))
        scores[name] = {"correct": hits, "ticks": sum(map(len, seq)),
                        "lut_sha256": sha256(lut).hexdigest()}
        if not learned and seq != views["canonical"]:
            raise ValueError("public adapter is not invertible")
        views[name] = seq
    return views, scores


def audit(splits):
    seen, report = set(), {}
    for split, groups in splits.items():
        layout = SPEC["splits"][split]
        expected = [(c, i) for c, n in layout.items() if c != "key" for i in range(n)]
        if [(g.cell, g.index) for g in groups] != expected:
            raise ValueError("missing, misplaced or extra groups")
        digest = sha256()
        counts, balance = {}, {}
        for g in groups:
            if (g.delay not in SPEC["delay"] or len(g.noise) != len(g.words[0]) or
                    not set(g.noise).issubset(SPEC["decoder_test"])):
                raise ValueError("unexpected delay or renderer variant")
            a, b = g.words[0], g.words[-1]
            if g.cell == "unknown":
                if trace(a)[-1] != 3 or len(g.words) != 1:
                    raise ValueError("bad abstention control")
            else:
                if (len(g.words) != 2 or len(a) != len(b) or
                        sorted([trace(a)[-1], trace(b)[-1]]) != [1, 2]):
                    raise ValueError("invalid complementary pair")
                for r in range(2):
                    x, y = render(a, g.noise, r), render(b, g.noise, r)
                    if x[-g.delay-1:] != y[-g.delay-1:]:
                        raise ValueError("leaking raw probe")
            for word in g.words:
                if word in seen:
                    raise ValueError("duplicate episode")
                seen.add(word)
                head, tail = word[:-1-g.delay], word[-1-g.delay:-1]
                if (any(x not in range(4, 9) for x in tail) or
                        sum(x != 8 for x in tail) != round(g.delay * SPEC["draft_rates"][g.density])):
                    raise ValueError("incorrect delay composition")
                if g.cell == "reset" and (head[2] != 12 or head.count(12) != 1 or
                                          trace(word)[-1] != trace(word[3:])[-1]):
                    raise ValueError("invalid stale prefix")
                if g.cell == "interleave" and 12 in head:
                    raise ValueError("unexpected reset")
                if g.changed is not None:
                    recent = list(head[head.rfind(b"\x0c")+1:])
                    writes = [i for i, x in enumerate(recent) if x < 4]
                    same = [i for i in writes if recent[i] // 2 == recent[-1] // 2]
                    if (len(writes) != 3 or len(same) != 2 or same[-1] != len(recent)-1 or
                            (recent[same[0]] != recent[-1]) != g.changed or
                            not any(4 <= x < 8 for x in recent[same[0]+1:-1]) or
                            same[0] != writes[int(g.cell != "reset")]):
                        raise ValueError("missing ordered interleaving")
                if word[-1] == 11:
                    mixed = any(4 <= e <= 7 for e in word)
                    if mixed != (g.cell in ("interleave", "reset") and split == "locked") or (
                            not mixed and any(sum(x // 2 == z for x in word) > 1 for z in (0, 1))):
                        raise ValueError("composition contamination")
                digest.update(bytes([len(word)]) + word + g.noise)
            counts[g.cell] = counts.get(g.cell, 0) + 1
            bucket = balance.setdefault(g.cell, {})
            for axis, value in (("query", a[-1]), ("delay", g.delay), ("density", g.density),
                                ("change", g.changed)):
                bins = bucket.setdefault(axis, {})
                bins[str(value)] = bins.get(str(value), 0) + 1
        report[split] = {"groups": counts, "sha256": digest.hexdigest(), "balance": balance}
    return report
