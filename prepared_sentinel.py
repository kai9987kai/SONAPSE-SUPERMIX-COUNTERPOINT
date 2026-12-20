"""Prepare both V11 workload settings from one setup. Read a fixed plan offline."""
import argparse
from base64 import b64decode,b64encode
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from challenge.learn import ACCESS,PROBES,TREE,probe_word
from counterpoint.export import decode,encode
from prepared_replay import Step,PORTS,LIMIT,_label

FORMAT = "counterpoint.prepared.v11"
PANELS = ("pulse","blackout","duplex","rotary","eclipse","outage","ring","tile","paired")
WORKLOADS = {"inspected":"targeted","standard":"standard"}
ANCHORS = tuple(p+q for p in ACCESS for q in (*PROBES,(11,)))
SETUP = "96783a1b03146eb8ab4278e80f4939eb54af90710e00b3caa8b91d0ca5528368"


def _contract(seed,panel,trusted):
    if trusted is not True or type(seed) is not int or panel not in PANELS:
        raise ValueError("requires an integer seed and a supported, trusted connector and schedule")


def _setup(labels):
    answers = tuple(map(_label,labels))
    if len(answers)!=72 or sha256(bytes(answers)).hexdigest()!=SETUP:
        raise ValueError("the V11 forecasts require the registered setup")
    return answers


def verified_anchor(anchor):
    """Validate the setup on the final anchor request, before buying any tests."""
    labels = []
    def query(word):
        if len(labels)>=72 or tuple(word)!=ANCHORS[len(labels)]:
            raise ValueError("unexpected setup request")
        labels.append(_label(anchor(word)))
        if len(labels)==72:
            _setup(labels)
        return labels[-1]
    return query


def prepare(anchor,seed,panel,*,trusted_layout=False):
    """Simulate all four placements without accessing an installed device."""
    _contract(seed,panel,trusted_layout)
    from sentinel import replay
    setup = _setup(anchor(w) for w in ANCHORS)
    signatures = tuple(setup[i:i+3] for i in range(0,len(setup),4))
    world = replay.space(signatures)
    legend = replay.roles(world,signatures)
    order = replay.layout(seed,panel)
    programs = []
    maps = {name:{} for name in WORKLOADS}
    for wiring in replay.layouts(panel,order):
        truth = legend[wiring]
        def assumed(q):
            answer, = [n for n,votes in enumerate(world.votes[q],1) if truth & votes]
            return answer
        labels = iter(zip(ANCHORS,setup,strict=True))
        def cached(word):
            query,y = next(labels)
            if word!=query:
                raise ValueError("changed setup vocabulary")
            return y
        models,record = replay.fit(cached,assumed,seed,(1,2),panel,tuple(WORKLOADS.values()))
        if next(labels,None) is not None or record["layout"]!=order:
            raise ValueError("incomplete setup or different connector")
        for name,arm in WORKLOADS.items():
            prefix = ""
            row = record["arms"][arm]
            for k,count in enumerate(row["remaining"]):
                idx = None
                if k in (2,4):
                    data = encode(models[k//2][arm])
                    if data not in programs:
                        programs.append(data)
                    idx = programs.index(data)
                q = row["order"][k] if k<4 else None
                node = [q,count,idx]
                if maps[name].setdefault(prefix,node)!=node:
                    raise ValueError("decision depends on hidden wiring")
                if q is not None:
                    prefix += str(row["labels"][k][1])
    doc = dict(format=FORMAT,seed=seed,panel=panel,setup=setup,order=order,paths=maps,
               tables=[b64encode(raw).decode("ascii") for raw in programs])
    raw = (json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n").encode()
    if len(raw)>LIMIT:
        raise ValueError("plan size limit exceeded")
    return raw


def _node(panel,key,node,tables):
    q,count,i = node
    if (len(key)>4 or set(key)-set("123") or type(count) is not int or not 1<=count<=840
            or (i is not None)!=(len(key) in (2,4))
            or (i is not None and (type(i) is not int or not 0<=i<len(tables)))
            or (q is None)!=(len(key)==4)):
        raise ValueError("invalid node or controller")
    data = None if i is None else tables[i]
    if q is None:
        return Step(None,None,None,count,data)
    s,e,j = q
    if (any(type(x) is not int for x in q) or not 0<=s<18 or not 0<=e<9 or not 0<=j<3 or
            ((s,e) in TREE and e<4) or
            (panel in ("pulse","duplex","rotary") and len(key)%2 and (s<9 or j!=2)) or
            (panel in ("blackout","eclipse","outage") and len(key)>=2 and j==2)):
        raise ValueError("question outside schedule")
    return Step(tuple(q),probe_word((s,e),j),len(ACCESS[s])+1,count,data)


class Plan:
    """Pin one workload and use the paid answer prefix as a resumable cursor."""
    def __init__(self,data,expected_sha256,seed,panel,*,workload,trusted_layout=False):
        _contract(seed,panel,trusted_layout)
        if workload not in WORKLOADS or len(data)>LIMIT or sha256(data).hexdigest()!=expected_sha256:
            raise ValueError("choose a valid workload and check the trusted plan digest")
        obj = json.loads(data)
        self.order = tuple(Random(seed+227411).sample(PORTS,4))
        if (obj["format"]!=FORMAT or type(obj["seed"]) is not int or obj["seed"]!=seed or
                obj["panel"]!=panel or tuple(obj["order"])!=self.order or
                set(obj["paths"])!=set(WORKLOADS) or not 1<=len(obj["tables"])<=16):
            raise ValueError("wrong plan, seed or schedule")
        self.setup = _setup(obj["setup"])
        tables = [b64decode(s,validate=True) for s in obj["tables"]]
        if any(len(decode(b))!=18 for b in tables):
            raise ValueError("invalid CPT1 controller")
        self.workload = workload
        for name,nodes in obj["paths"].items():
            steps = {k:_node(panel,k,v,tables) for k,v in nodes.items()}
            if "" not in steps or steps[""].remaining!=840:
                raise ValueError("missing root")
            for k,s in steps.items():
                if (k and (k[:-1] not in steps or s.remaining>steps[k[:-1]].remaining)
                        or len(k)<4 and not any(k+y in steps for y in "123")):
                    raise ValueError("unreachable or missing step")
                if any(steps[k[:i]].coordinate==s.coordinate for i in range(len(k))):
                    raise ValueError("repeated question")
            if name==workload:
                self._steps = steps

    def step(self,answers=()):
        if len(answers)>4:
            raise ValueError("at most two early replays")
        key = "".join(str(_label(y)) for y in answers)
        if key not in self._steps:
            raise ValueError("answers contradict the trusted setup or drawing")
        return self._steps[key]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan",type=Path)
    parser.add_argument("--sha256",required=True)
    parser.add_argument("--seed",type=int,required=True)
    parser.add_argument("--panel",choices=PANELS,required=True)
    parser.add_argument("--workload",choices=WORKLOADS,required=True)
    parser.add_argument("--trusted-layout",action="store_true",required=True)
    parser.add_argument("--answers",default="")
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    try:
        with args.plan.open("rb") as f:
            plan = Plan(f.read(LIMIT+1),args.sha256,args.seed,args.panel,workload=args.workload,
                        trusted_layout=args.trusted_layout)
        step = plan.step(tuple(map(int,args.answers)))
        if args.out:
            if step.cpt1 is None:
                raise ValueError("finish a replay before exporting")
            if args.out.suffix!=".cpt" or args.out.resolve().is_relative_to(Path(__file__).resolve().parent/"runs"):
                raise ValueError("choose a new .cpt path outside the campaign archives")
            with args.out.open("xb") as f:
                f.write(step.cpt1)
        print(json.dumps(dict(seed=args.seed,panel=args.panel,workload=plan.workload,order=plan.order,
                              setup_answers=72,paid_answers=len(args.answers),next_coordinate=step.coordinate,
                              input_word=step.word,device_tick=step.device_tick,remaining=step.remaining,
                              cpt1_sha256=sha256(step.cpt1).hexdigest() if step.cpt1 else None)))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.error(str(exc))


if __name__=="__main__":
    main()
