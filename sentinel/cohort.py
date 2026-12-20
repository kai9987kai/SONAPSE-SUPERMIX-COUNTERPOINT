"""A pair of inspection cycles followed by delayed work, with and without a first job."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from random import Random

from balance import cohort as v10
from challenge.domain import (ARM,CANCEL,SWAP,FLIP_A,IDLE,QUERY_A,QUERY_B,RESET,trace)
from delta import cohort as v9

PRIMARY = ("dispatch","interlock","amend","unfilled")
REPLICATION = ("ticket","release","rewrite","absent")
INSPECTED = PRIMARY+REPLICATION
CELLS = v10.CELLS+INSPECTED
SUITES = dict(long=PRIMARY,short=REPLICATION,double=v10.PRIMARY,single=v9.PRIMARY)
CROSSING = 32**3


def tail(cell):
    return v9.PRIMARY[INSPECTED.index(cell)%4]


def predecessor(i):
    """Cross each final stratum with four first jobs and their 32 strata."""
    return v9.PRIMARY[i//32%4],i//128+256*(i%32)


def inspection(code):
    """Two complementary values make both a swap and an A flip observable."""
    if type(code) is not int or not 0<=code<32:
        raise ValueError("invalid write check")
    bit = code>>4
    cancel = (code>>2)&1
    # Without CANCEL the two gaps coalesce. Use a binary length in that case.
    before = ((code>>3)&1)*(2-cancel)
    return ([bit,3-bit,QUERY_A,QUERY_B,ARM]+[IDLE]*before+
            [CANCEL]*cancel+[IDLE]*((code>>1)&1)+
            [FLIP_A if code&1 else SWAP,QUERY_A,QUERY_B,RESET])


@lru_cache(64)
def order(key,cell,stratum):
    """Every ordered pair of checks occurs once in each terminal stratum."""
    return Random(f"checks/{key}/{cell}/{stratum}").sample(range(1024),1024)


def draw(key,cell,i):
    if cell not in INSPECTED or type(i) is not int or not 0<=i<CROSSING:
        raise ValueError("unknown inspection or index")
    pair = order(key,cell,i%32)[i//32]
    start = []
    if cell in PRIMARY:
        pre,j = predecessor(i)
        start = v9._draw(f"inspection/{key}/{cell}/pre",pre,j)["words"][0]+[RESET]
    start += inspection(pair//32)+inspection(pair%32)
    final = v9._draw(f"inspection/{key}/{cell}/tail",tail(cell),i)
    return dict(cell=cell,index=i,words=[start+w for w in final["words"]],delay=final["delay"])


def split(g):
    """Split a record into optional predecessor, two check IDs and final pair."""
    cell = g["cell"]
    x,y = g["words"]
    begin = 0
    if cell in PRIMARY:
        begin = x.index(RESET)+1
        if not 121<=begin<=128:
            raise ValueError("invalid first job")
    prefix = x[:begin-1] if begin else []
    codes = []
    for _ in range(2):
        end = x.index(RESET,begin)+1
        found = _CODES.get(bytes(x[begin:end]))
        if found is None:
            raise ValueError("malformed write check")
        codes.append(found)
        begin = end
    if (x[:begin]!=y[:begin] or not 120<=len(x)-begin<=127 or len(x)!=len(y)
            or RESET in x[begin:] or RESET in y[begin:]):
        raise ValueError("inspection prefix mismatch")
    return prefix,tuple(codes),x[begin:],y[begin:]


_CODES = {bytes(inspection(i)):i for i in range(32)}


def audit(groups,cell,expected=CROSSING):
    """Parse each actual history and certify the crossing independently of its key."""
    if cell not in INSPECTED or len(groups)!=expected or expected%32 or not 32<=expected<=CROSSING:
        raise ValueError("invalid inspection block")
    if len(_CODES)!=32:
        raise ValueError("inspection settings must have unique event words")
    seen,components,checks = set(),set(),set()
    counts = {}
    digest = sha256()
    for i,g in enumerate(groups):
        if (set(g)!={"cell","index","words","delay"} or type(g["index"]) is not int or
                g["index"]!=i or g["cell"]!=cell or len(g["words"])!=2 or
                any(type(x) is not int or not 0<=x<=RESET for w in g["words"] for x in w)):
            raise ValueError("bad inspection metadata")
        prefix,(left,right),a,b = split(g)
        key = (i%32,left,right)
        if key in checks:
            raise ValueError("repeated ordered checks within stratum")
        checks.add(key)
        if prefix:
            pre,j = predecessor(i)
            variants,_,_ = v9._pair(pre,j,observed=prefix)
            if prefix not in variants:
                raise ValueError("invalid preceding job")
            counts.setdefault("predecessor",Counter())[pre] += 1
        for w in ([prefix] if prefix else [])+[a,b]:
            raw = bytes(w)
            if raw in components:
                raise ValueError("repeated component")
            components.add(raw)
        suffix = dict(g,cell=tail(cell),words=[a,b])
        info = {}
        sign = v9._audit_pair(suffix,tail(cell),i,info)
        if i%32==0:
            first = sign
        elif sign!=first:
            raise ValueError("orientation mismatch")
        x,y = g["words"]
        labels = [trace(w) for w in (x,y)]
        if labels[0][:-1]!=labels[1][:-1] or labels[0][-1]==labels[1][-1]:
            raise ValueError("premature or absent contrast")
        for w in (x,y):
            raw = bytes(w)
            if raw in seen:
                raise ValueError("duplicate inspection history")
            seen.add(raw)
            digest.update(len(raw).to_bytes(2,"little")+raw)
        for field in ("delay","first_answer","query","pattern"):
            counts.setdefault(field,Counter()).update(info[field])
        for field,n in (("length",len(x)),("check_a",left),("check_b",right),
                        ("cue_index",len(x)-len(a)+int(next(iter(info["cue_index"]))))):
            counts.setdefault(field,Counter())[str(n)] += 1
    required = ({"1":expected//4,"2":expected//4,"3":expected//2} if tail(cell)=="phantom"
                else {"1":expected//2,"2":expected//2})
    if counts["first_answer"]!=required:
        raise ValueError("unbalanced answers")
    return dict(groups=expected,episodes=len(seen),ticks=sum(map(len,seen)),
                counts={cell:expected},balance={cell:counts},ordered_checks=len(checks),
                distinct_jobs=len(components),sha256=digest.hexdigest())


def pieces(g):
    if g["cell"] in INSPECTED:
        prefix,_,a,b = split(g)
        return ([prefix] if prefix else [])+[a,b]
    if g["cell"] in v10.PRIMARY:
        return v10.segments(g)
    return ()
