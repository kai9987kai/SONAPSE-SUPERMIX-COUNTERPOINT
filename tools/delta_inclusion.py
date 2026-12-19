"""Does changing an imperfect controller preserve every previously clean history?"""
from collections import deque
from hashlib import sha256
import json

from tools.audit_delta import Predictor, flags, v8
from tools.verify_v2 import decode, product


def lost(reference, old, new):
    """Shortest word accepted by old but not new, or None for inclusion."""
    start = (0,0,0)
    queue,seen = deque([(start,[])]),{start}
    while queue:
        (a,b,c),prefix = queue.popleft()
        for x in range(len(reference[a])):
            i,y = reference[a][x]
            j,u = old[b][x]
            if y!=u:
                continue
            k,v = new[c][x]
            if y!=v:
                return prefix+[x]
            state = (i,j,k)
            if state not in seen:
                queue.append((state,prefix+[x]))
                seen.add(state)
    return None


def certificate():
    model = Predictor()
    identity = tuple(range(9))
    programs = {bit:model.table(bit.bit_length()-1,identity) for bit in flags(model.top)}
    # Permuting the canonical device merely permutes the same 24 compiled tables.
    if len(set(programs.values()))!=24:
        raise ValueError("expected 24 unique leaders")
    for key in model.wirings:
        if set(programs.values())!={model.table(b.bit_length()-1,key) for b in programs}:
            raise ValueError("incomplete canonicalization")
    reference = decode(programs[model.wirings[identity]])
    if product(reference)[1]:
        raise ValueError("incorrect reference controller")
    name = {bit:''.join('ACSI'[v8.KEYS.index(key[i])] for i in v8.KEYS)
            for key,bit in model.wirings.items()}
    wrong = {name[b]:decode(t) for b,t in programs.items() if product(decode(t))[1]}
    checks = {a:{b:lost(reference,wrong[a],wrong[b]) for b in sorted(wrong) if b!=a}
              for a in sorted(wrong)}
    counter = [w for row in checks.values() for w in row.values() if w is not None]
    return dict(leaders={name[b]:sha256(t).hexdigest() for b,t in programs.items()},
                imperfect=len(wrong),comparisons=sum(map(len,checks.values())),
                losses=len(counter),longest_shortest_loss=max(map(len,counter)),
                witnesses=checks)


if __name__=="__main__":
    print(json.dumps(certificate(),indent=2))
