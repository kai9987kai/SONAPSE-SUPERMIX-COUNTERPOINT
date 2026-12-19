"""Public unlabelled training workloads. No device, oracle or evaluation imports."""
from hashlib import sha256
from random import Random
import numpy as np

ARM, CANCEL, SWAP, FLIP, IDLE, A, B, XOR, RESET = range(4,13)
BANKS = ("value","guard","write","location")
PATTERNS = ((FLIP,), (SWAP,), (SWAP,SWAP,FLIP,FLIP), (FLIP,SWAP))
SIZE = 4096
KEY = 1270318


def phrase(rng, bank, index):
    """Draw two instruction sequences differing at a single decision."""
    pattern = PATTERNS[index % 4]
    cancel = index // 4 % 2
    n = rng.randrange(12,27)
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
            seq.extend([ARM,(op,ARM),rng.randrange(2),op,rng.randrange(2,4)])
        if not j%4:
            pos = rng.randrange(4)
        if cancel and j%4==pos:
            seq.extend([ARM,CANCEL,op])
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
    seq.extend([IDLE]*rng.randrange(1,6)+[rng.choice((XOR,A+motion))])
    def pair():
        return tuple(bytes(x if isinstance(x,int) else x[k] for x in seq) for k in (0,1))
    first = pair()
    i, = [i for i,x in enumerate(seq) if isinstance(x,tuple)]
    if bank=="guard":
        seq[i-2] ^= 1
    if bank=="write":
        seq[i+1] ^= 1
    return first,pair()


def practice(table, size=SIZE, key=KEY):
    rng = Random(key)
    def final(w):
        state = 0
        for x in w:
            state,y = table[state][x]
        return y
    def select(bank,i):
        a,b = phrase(rng,bank,i)
        if bank in ("write","guard") and final(a[0])==final(a[1]):
            a = b
        if final(a[0])==final(a[1]):
            raise ValueError("non-contrasting rehearsal")
        return a
    return tuple(select(bank,i) for bank in BANKS for i in range(size))


def fingerprint(pairs):
    digest = sha256()
    for pair in pairs:
        for word in pair:
            digest.update(bytes([len(word)])+word)
    return digest.hexdigest()


def agreement(tables, identity, pairs):
    """Compare predicted trajectories to another hypothesis. No observed labels."""
    words = [word for pair in pairs for word in pair]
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
    expected = list(steps(tables[identity]))
    counts = {}
    for name,rows in tables.items():
        clean = np.ones(len(words),bool)
        for y,z in zip(expected,steps(rows),strict=True):
            clean &= y==z
        scores = clean.reshape(len(BANKS),-1,2).all(axis=2).sum(axis=1)
        counts[name] = tuple(map(int,scores))
    return counts
