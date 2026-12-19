"""V9 paired histories with varying edit repertoires and concealed late decisions."""
from collections import Counter
from hashlib import sha256
from random import Random

from apex import cohort as previous
from challenge.domain import (ARM, CANCEL, SWAP, FLIP_A, IDLE, QUERY_A, QUERY_B,
                              QUERY_XOR, RESET, UNKNOWN, trace)
from challenge.layouts import DELAYS, EDITS, QUERIES
from frontier.cohort import Batch
from pinpoint.cohort import _Script, _inspect

PRIMARY = ("curtain", "hinge", "fuse", "phantom")
CELLS = previous.CELLS + PRIMARY
_PATTERNS = ((FLIP_A,), (SWAP,), (SWAP, SWAP, FLIP_A, FLIP_A), (FLIP_A, SWAP))
_READS = (IDLE, *QUERIES)


def _transparent(cover, carrier):
    """Safe observations or decoy writes that cannot expose a contrast."""
    if cover == "phantom":
        return (IDLE, QUERY_XOR)
    if cover == "curtain":
        return (IDLE, QUERY_XOR, QUERY_A+1-carrier)
    if cover == "fuse":
        decoy = 1-carrier
        return (IDLE, QUERY_A+decoy, 2*decoy, 2*decoy+1)
    return _READS


def _stage(p, op, cover, carrier, cancelled):
    """Execute one armed edit and its spent duplicate. Track swaps."""
    after = carrier ^ int(op == SWAP)
    if cancelled:
        p.events.extend([ARM, CANCEL, op, ARM, op, op])
    else:
        before = _transparent(cover, carrier)
        later = _transparent(cover, after)
        choices = ([(v, ARM, op, op) for v in before + (op,)] +
                   [(ARM, v, op, op) for v in before + (ARM,)] +
                   [(ARM, op, op, v) for v in later + (op,)])
        if p.observed is None:
            stage = p.rng.choice(choices)
        else:
            start = len(p.events)
            stage = tuple(p.observed[start:start+4])
            if stage not in choices:
                raise ValueError("invalid stage")
        p.events.extend(stage)
    return after


def _pair(cell, i, rng=None, observed=None):
    delay, mode = DELAYS[i % 4], i//4 % 4
    cancel = bool(i//16 % 2)
    pattern = _PATTERNS[mode]
    fixed = 4 if cell in ("curtain", "phantom") else 8

    def cost(k):
        return 4*k + 2*cancel*(k//4)

    low = max(120, fixed+cost(12)+delay+1)
    length = rng.randint(low,127) if observed is None else len(observed)
    if not low <= length <= 127:
        raise ValueError("invalid length")
    available = length - fixed - delay - 1
    k = 12
    while cost(k+1) <= available:
        k += 1
    p = _Script(rng, observed)
    w = p.events
    p.pick(QUERIES)
    for _ in range(available-cost(k)):
        p.pick(_READS)
    carrier, cover = 0, None
    if cell in ("curtain","phantom"):
        # Difference in bit value or bit location. The other slot is empty.
        w.append((0,1) if cell == "curtain" else (0,2))
        cover = cell
    else:
        p.pick((0,1))
        p.pick((2,3))

    for j in range(k):
        if cell == "fuse" and j == k//2:
            # One copy spends ARM before the write. The other spends it
            # afterward. Choose a value different from the old B so that
            # even a swap in the second copy creates a contrast in A.
            a = 2-trace(w+[QUERY_B])[-1]
            op = pattern[0]
            w.extend([ARM, (op, ARM), a, op])
            p.pick((2,3))
            carrier, cover = 0, "fuse"
        cancelled = False
        if cancel and j < (k//4)*4:
            if j%4 == 0:
                interruptions = 0
                if observed is None:
                    at = rng.randrange(4)
            cancelled = (j%4 == at if observed is None else
                         observed[len(w):len(w)+2] == [ARM,CANCEL])
            interruptions += int(cancelled)
            if j%4 == 3 and interruptions != 1:
                raise ValueError("invalid cancellation count")
        carrier = _stage(p, pattern[j%len(pattern)], cover, carrier, cancelled)

    if cell == "hinge":
        # At the hinge, a guard choice changes the outcome of the last
        # operation. Its operand A comes from the entire preceding path.
        a = trace(w+[QUERY_A])[-1]-1
        w.extend([2+(1-a), ARM if cancel else IDLE,
                  (CANCEL, IDLE) if cancel else (ARM, IDLE), pattern[0]])
        p.pick((2,3))
        carrier = 0
    elif cell in ("curtain","phantom"):
        if cell == "phantom":
            carrier = 0
        decoy = 1-carrier
        p.pick((2*decoy, 2*decoy+1))
        w.append(QUERY_A+decoy)

    parity = (i//2 ^ i//32) % 2
    w.extend([IDLE]*delay + [QUERY_XOR if parity else QUERY_A+carrier])
    if len(w) != length:
        raise ValueError("mis-sized script")
    cue, = [j for j,v in enumerate(w) if isinstance(v,tuple)]
    x, y = w.copy(), w.copy()
    x[cue], y[cue] = w[cue]
    if cell == "phantom":
        # Exactly one twin still has A. Complementing the original bit
        # complements that answer, even when the question asks for parity.
        wanted = 1 + ((i % 2) ^ (mode % 2))
        if min(trace(x)[-1],trace(y)[-1]) != wanted:
            x[cue] ^= 1
            y[cue] ^= 1
    return [x,y], k, cue


def _draw(key, cell, i):
    rng = Random(f"pending/v9/locked/{key}/{cell}/{i}")
    words, _, _ = _pair(cell, i, rng=rng)
    block = Random(f"orientation/v9/locked/{key}/{cell}/{i//32}")
    direction = (i % 32).bit_count() % 2 ^ block.randrange(2)
    label = trace(words[0])[-1]
    if (int(label == UNKNOWN) if cell == "phantom" else label-1) != direction:
        words.reverse()
    return dict(cell=cell, index=i, words=words, delay=DELAYS[i % 4])


def generate(split, key, n):
    groups = previous.generate(split, f"v9/{key}", n)
    if split == "locked":
        groups.extend(_draw(key, c, i) for c in PRIMARY for i in range(n))
    return groups


def _audit_pair(g, cell, i, counts):
    if (set(g) != {"cell","index","words","delay"} or g["cell"] != cell or
            type(g["index"]) is not int or g["index"] != i or
            type(g["delay"]) is not int or g["delay"] != DELAYS[i % 4] or
            len(g["words"]) != 2):
        raise ValueError("invalid pair metadata")
    x,y = g["words"]
    if (len(x) != len(y) or any(type(v) is not int or not 0 <= v <= RESET
                               for w in (x,y) for v in w)):
        raise ValueError("invalid history")
    expected, stages, cue = _pair(cell, i, observed=x)
    if [x,y] != expected and [y,x] != expected:
        raise ValueError("wrong script or cue")
    a, b = trace(x), trace(y)
    if a[:-1] != b[:-1]:
        raise ValueError("premature distinguishing output")
    labels = (a[-1], b[-1])
    if cell == "phantom":
        if labels.count(UNKNOWN) != 1 or min(labels) not in (1, 2):
            raise ValueError("invalid missing-value pair")
    elif sorted(labels) != [1, 2]:
        raise ValueError("expected opposite answers")
    for w in (x,y):
        active, spent, adjacent = _inspect(w)
        if min(active,spent,adjacent) < 12:
            raise ValueError("insufficient active and spent edits")
        if set(w).intersection(EDITS) != set(_PATTERNS[i//4 % 4]):
            raise ValueError("unexpected edit repertoire")
        for name,value in (("active_edits", active), ("inactive_edits", spent),
                           ("adjacent_edits", adjacent), ("cancellations",w.count(CANCEL))):
            counts.setdefault(name, Counter())[str(value)] += 1
    for name,value in (("length",len(x)), ("stages",stages), ("cue_index",cue),
                       ("delay",g["delay"]), ("query",x[-1]), ("first_answer",labels[0]),
                       ("pattern",i//4 % 4)):
        counts.setdefault(name, Counter())[str(value)] += 1
    direction = int(labels[0] == UNKNOWN) if cell == "phantom" else labels[0]-1
    return direction ^ ((i % 32).bit_count() % 2)


def audit(groups, split, n):
    if type(n) is not int or n < 32 or n % 32:
        raise ValueError("groups per cell must be a positive multiple of 32")
    if split != "locked":
        return previous.audit(groups, split, n)
    if len(groups) != n * len(CELLS):
        raise ValueError("wrong group count")
    cut = n * len(previous.CELLS)
    balance = previous.audit(groups[:cut], split, n)["balance"]
    digest, seen = sha256(), set()
    for pos,g in enumerate(groups):
        if pos >= cut:
            cell = CELLS[pos//n]
            sign = _audit_pair(g, cell, pos % n, balance.setdefault(cell, {}))
            if pos % 32 == 0:
                orientation = sign
            elif orientation != sign:
                raise ValueError("wrong block orientation")
        for word in g["words"]:
            raw = bytes(word)
            if raw in seen:
                raise ValueError("duplicate history")
            seen.add(raw)
            digest.update(bytes([len(raw)]) + raw)
    for cell in PRIMARY:
        expected = ({"1": n//4, "2": n//4, "3": n//2} if cell == "phantom"
                    else {"1": n//2, "2": n//2})
        if balance[cell]["first_answer"] != expected:
            raise ValueError("unbalanced orientation")
    return dict(groups=len(groups), episodes=len(seen), ticks=sum(map(len, seen)),
                counts={c:n for c in balance}, sha256=digest.hexdigest(), balance=balance)
