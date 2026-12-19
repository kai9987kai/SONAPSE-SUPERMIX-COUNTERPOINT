"""Two consecutive independent jobs separated by a real reset."""
from collections import Counter
from hashlib import sha256

from challenge.domain import RESET, trace
from delta import cohort as previous
from .batch import Batch

REPLICATION = previous.PRIMARY
PRIMARY = ("parcel","switch","overwrite","blank")
CELLS = previous.CELLS + PRIMARY


def predecessor(i):
    """Cross all four predecessor tasks and 32 strata with each suffix stratum."""
    return REPLICATION[i//32 % 4], i//128 % 32 + 32*(i//4096 + 2*(i%32))


def _draw(key,cell,i):
    pre,j = predecessor(i)
    source = REPLICATION[PRIMARY.index(cell)]
    prefix = previous._draw(f"v10/{key}/first/{cell}",pre,j)["words"][0]
    tail = previous._draw(f"v10/{key}/second",source,i)
    return dict(cell=cell,index=i,words=[prefix+[RESET]+w for w in tail["words"]],delay=tail["delay"])


def generate(split,key,n):
    groups = previous.generate(split,f"v10/{key}",n)
    if split=="locked":
        groups.extend(_draw(key,c,i) for c in PRIMARY for i in range(n))
    return groups


def segments(group):
    x,y = group["words"]
    if not 241<=len(x)<=255 or len(y)!=len(x) or x.count(RESET)!=1 or y.count(RESET)!=1:
        raise ValueError("expected two jobs")
    r = x.index(RESET)
    if x[:r+1]!=y[:r+1] or not 120<=r<=127:
        raise ValueError("expected a common first job")
    return x[:r],x[r+1:],y[r+1:]


def _audit_pair(g,cell,i,counts):
    if (set(g)!={"cell","index","words","delay"} or g["cell"]!=cell or
            type(g["index"]) is not int or g["index"]!=i or
            any(type(v) is not int or not 0<=v<=RESET for w in g["words"] for v in w)):
        raise ValueError("invalid paired jobs")
    pre,j = predecessor(i)
    source = REPLICATION[PRIMARY.index(cell)]
    prefix,x,y = segments(g)
    possible,k,_ = previous._pair(pre,j,observed=prefix)
    if prefix not in possible:
        raise ValueError("invalid first job")
    # Parse every event of both jobs. The first job is identical on both sides.
    suffix = dict(g,cell=source,words=[x,y])
    details = {}
    sign = previous._audit_pair(suffix,source,i,details)
    first,second = map(trace,g["words"])
    if first[:-1]!=second[:-1] or first[-1]==second[-1]:
        raise ValueError("invalid delayed contrast")
    for name in ("delay","query","first_answer","pattern"):
        counts.setdefault(name,Counter()).update(details[name])
    for name,v in (("length",len(first)),("predecessor",pre),("reset",len(prefix)),
                   ("stages",k+int(next(iter(details["stages"])))),
                   ("cue_index",len(prefix)+1+int(next(iter(details["cue_index"]))))):
        counts.setdefault(name,Counter())[str(v)] += 1
    return sign


def audit(groups,split,n):
    if split!="locked":
        return previous.audit(groups,split,n)
    if type(n) is not int or n<32 or n%32 or len(groups)!=len(CELLS)*n:
        raise ValueError("invalid cohort size")
    cut = n*len(previous.CELLS)
    balance = previous.audit(groups[:cut],split,n)["balance"]
    digest,seen,parts = sha256(),set(),set()
    for pos,g in enumerate(groups):
        if pos>=cut:
            cell = CELLS[pos//n]
            sign = _audit_pair(g,cell,pos%n,balance.setdefault(cell,{}))
            if pos%32==0:
                orientation = sign
            elif sign!=orientation:
                raise ValueError("wrong orientation")
            for w in segments(g):
                raw = bytes(w)
                if raw in seen or raw in parts:
                    raise ValueError("reused job")
                parts.add(raw)
        for w in g["words"]:
            raw = bytes(w)
            if raw in seen:
                raise ValueError("reused history")
            seen.add(raw)
            digest.update(bytes([len(raw)])+raw)
    for c in PRIMARY:
        expected = ({"1":n//4,"2":n//4,"3":n//2} if c=="blank" else {"1":n//2,"2":n//2})
        if balance[c]["first_answer"]!=expected:
            raise ValueError("unbalanced terminal answers")
    return dict(groups=len(groups),episodes=len(seen),ticks=sum(map(len,seen)),
                counts={c:n for c in balance},sha256=digest.hexdigest(),balance=balance,
                distinct_jobs=len(parts))
