"""Public unlabelled training workloads. No device, oracle or evaluation imports."""
from hashlib import sha256
from itertools import product
from random import Random
import numpy as np

ARM, CANCEL, SWAP, FLIP, IDLE, A, B, XOR, RESET = range(4,13)
BANKS = ("value","guard","write","location")
PATTERNS = ((FLIP,), (SWAP,), (SWAP,SWAP,FLIP,FLIP), (FLIP,SWAP))
SIZE = 2048
BLOCKS = 32
KEY = 1573247


def phrase(rng, bank, index):
    """Draw two instruction sequences differing at a single decision."""
    pattern = PATTERNS[index % 4]
    cancel = index // 4 % 2
    delay = rng.choice((8,16,32,64))
    overhead = 5 if bank in ("value","location") else 9
    length = rng.randrange(max(120,delay+48+6*cancel+overhead),128)
    room = length-delay-overhead
    n = max(x for x in range(12,30) if x*4+cancel*2*(x//4)<=room)
    motion = 0
    # RESET is a training-only prefix. It never carries a paid answer.
    seq = [RESET]
    if bank=="value":
        seq.append((0,1))
    elif bank=="location":
        bit = rng.randrange(2)
        seq.append((bit,bit+2))
    else:
        seq.extend([rng.randrange(2),rng.randrange(2,4)])
    for j in range(n):
        op = pattern[j%len(pattern)]
        if bank=="write" and j==n//2:
            motion = 0
            seq.extend([ARM,(pattern[0],ARM),rng.randrange(2),pattern[0],rng.randrange(2,4)])
        if not j%4:
            pos = rng.randrange(4)
        if cancel and j%4==pos and j<4*(n//4):
            seq.extend([ARM,CANCEL,op,ARM,op,op])
            motion ^= int(op==SWAP)
            continue
        def extra():
            if bank=="location":
                return (IDLE,XOR)
            if bank=="value":
                return (IDLE,XOR,B-motion)
            if bank=="write" and j>=n//2:
                return (IDLE,B-motion,2-2*motion,3-2*motion)
            return (IDLE,A,B,XOR)
        slot = rng.randrange(3)
        if slot==0:
            seq.append(rng.choice(extra()+(op,)))
        seq.append(ARM)
        if slot==1:
            seq.append(rng.choice(extra()+(ARM,)))
        seq.extend([op,op])
        motion ^= int(op==SWAP)
        if slot==2:
            seq.append(rng.choice(extra()+(op,)))
    if bank=="guard":
        seq.extend([rng.randrange(2,4),ARM if cancel else IDLE,
                    (CANCEL if cancel else ARM,IDLE),pattern[0],rng.randrange(2,4)])
        motion = 0
    elif bank in ("value","location"):
        if bank=="location":
            motion = 0
        seq.extend([2-2*motion+rng.randrange(2),B-motion])
    seq.extend([IDLE]*delay+[rng.choice((XOR,A+motion))])
    def pair():
        return tuple(bytes(x if isinstance(x,int) else x[k] for x in seq) for k in (0,1))
    first = pair()
    i, = [i for i,x in enumerate(seq) if isinstance(x,tuple)]
    return first,i


def practice(table, size=SIZE, key=KEY):
    rng = Random(key)
    def final(w):
        state = 0
        for x in w:
            state,y = table[state][x]
        return y
    def select(bank,i):
        a,cue = phrase(rng,bank,i)
        # Choose unequal operands so the truth hypothesis would visibly
        # change either register on a swap. No action comes from a device.
        if bank in ("guard","write"):
            pos = cue-2 if bank=="guard" else cue+1
            prefix = a[0][:cue-2 if bank=="guard" else cue-1]
            other = final(prefix+bytes([A if bank=="guard" else B]))
            if other not in (1,2):
                raise ValueError("expected two initialized operands")
            bit = (2 if bank=="guard" else 0)+2-other
            a = tuple(w[:pos]+bytes([bit])+w[pos+1:] for w in a)
        if final(a[0])==final(a[1]):
            raise ValueError("non-contrasting rehearsal")
        return a
    return tuple(select(bank,i) for bank in BANKS for i in range(size))



def checks():
    """The full public space of write checks. No terminal labels are supplied."""
    return tuple(bytes((RESET,bit,3-bit,ARM) + (IDLE,)*(before*(2-abort)) + (CANCEL,)*abort +
                       (IDLE,)*after + (op,A,B))
                 for bit,before,abort,after,op in product(range(2),range(2),range(2),
                                                        range(2),(SWAP,FLIP)))


def masks(tables,words):
    """Compare each proposed program with a possible device on every tick."""
    width = max(map(len,words))
    frames = np.frombuffer(b"".join(w.ljust(width,bytes([RESET])) for w in words),
                           np.uint8).reshape(len(words),width).T.copy()
    def steps(rows):
        wire = np.asarray(rows,dtype=np.uint8).reshape(-1,2)
        state = np.zeros(len(words),np.uint8)
        for events in frames:
            edge = state*13+events
            state = wire[edge,0]
            yield wire[edge,1]
    expected = list(steps(tables[0]))
    for table in tables:
        clean = np.ones(len(words),bool)
        for x,y in zip(expected,steps(table),strict=True):
            clean &= x==y
        yield clean


def estimate(tables,blocks=BLOCKS,size=SIZE):
    """Factor repeated jobs at actual resets. All comparisons are hypothetical."""
    audits = [int(m.sum()) for m in masks(tables,checks())]
    singles = np.zeros(len(tables),np.int64)
    pair_counts = np.zeros((len(tables),len(BANKS)),np.int64)
    digest = sha256()
    seen = set()
    for chunk in range(blocks):
        words = [w for pair in practice(tables[0],size,KEY+chunk) for w in pair]
        for w in words:
            digest.update(bytes([len(w)])+w)
            if w in seen:
                raise ValueError("repeated practice word")
            seen.add(w)
        for i,m in enumerate(masks(tables,words)):
            singles[i] += m.sum()
            pair_counts[i] += m.reshape(len(BANKS),size,2).all(axis=2).sum(axis=1)
    return dict(sha256=digest.hexdigest(),size=size,blocks=blocks,first_key=KEY,
                banks=list(BANKS),words=len(seen),checks=len(checks()),audits=audits,
                singles=singles.tolist(),pairs=pair_counts.tolist())


def forecast(receipt,inspected):
    """Return [short,long] × relative program × bank clean-pair probabilities."""
    pair = np.asarray(receipt["pairs"],float)/(receipt["size"]*receipt["blocks"])
    single = np.asarray(receipt["singles"],float)[:,None]/receipt["words"]
    if inspected:
        pair *= (np.asarray(receipt["audits"],float)[:,None]/receipt["checks"])**2
    return np.stack([pair,pair*single])
