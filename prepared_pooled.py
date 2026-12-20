"""Prepare Pooled for a trusted Pulse or Blackout device. Reading needs only Python."""
import argparse
from base64 import b64decode, b64encode
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from counterpoint.export import decode,encode
from prepared_replay import PORTS, LIMIT
from prepared_sentinel import ANCHORS, Plan as EarlyPlan, _node, _setup

FORMAT = "counterpoint.prepared.pooled.v1"
POLICY = "ee30fadb67a1f2aa1c48f86d91a0c616a0633f85c7c45e0e8516f796f12d167a"
PANELS = ("pulse","blackout")


def _contract(seed,panel,trusted):
    if type(seed) is not int or trusted is not True or panel not in PANELS:
        raise ValueError("Pooled requires a trusted Pulse or Blackout device and integer seed")


def prepare(anchor,seed,panel,*,trusted_layout=False):
    """Ask only the common setup. Simulate each supported wiring from this setup."""
    _contract(seed,panel,trusted_layout)
    from pooled import replay
    if sha256(replay.POLICY.read_bytes()).hexdigest()!=POLICY:
        raise ValueError("wrong public policy")
    setup = _setup(anchor(w) for w in ANCHORS)
    sig = tuple(setup[i:i+3] for i in range(0,72,4))
    order = replay.v11.layout(seed,panel)
    world = replay.v11.space(sig)
    legend = replay.v11.roles(world,sig)
    nodes,controllers = {},[]
    for orientation in replay.v11.layouts(panel,order):
        truth = legend[orientation]
        def assumed(q):
            y, = [v for v,mask in enumerate(world.votes[q],1) if mask & truth]
            return y
        answers = iter(setup)
        tables,log = replay.fit(lambda _:next(answers),assumed,seed,(1,2),panel,trusted_layout=True)
        if next(answers,None) is not None or order!=log["layout"]:
            raise ValueError("incomplete setup or different public order")
        prefix = ""
        for k,count in enumerate(log["remaining"]):
            next_question = log["order"][k] if k<4 else None
            table = None
            if k in (2,4):
                raw = encode(tables[k//2])
                if raw not in controllers:
                    controllers.append(raw)
                table = controllers.index(raw)
            node = [next_question,count,table]
            if nodes.setdefault(prefix,node)!=node:
                raise ValueError("purchase would depend on the unknown wiring")
            if next_question is not None:
                prefix += str(log["labels"][k][1])
    data = dict(format=FORMAT,policy=POLICY,seed=seed,panel=panel,order=order,
                setup=setup,nodes=nodes,tables=[b64encode(b).decode("ascii") for b in controllers])
    raw = (json.dumps(data,sort_keys=True,separators=(",",":"))+"\n").encode()
    if len(raw)>LIMIT:
        raise ValueError("plan too large")
    return raw


class Plan(EarlyPlan):
    """Use the same four-answer prefix interface as the V11 reader."""
    def __init__(self,data,expected_sha256,seed,panel,*,trusted_layout=False):
        _contract(seed,panel,trusted_layout)
        if len(data)>LIMIT or sha256(data).hexdigest()!=expected_sha256:
            raise ValueError("expected a pinned Pooled plan")
        obj = json.loads(data)
        order = Random(seed+227411).sample(PORTS,4)
        if (obj["format"]!=FORMAT or obj["policy"]!=POLICY or type(obj["seed"]) is not int
                or obj["seed"]!=seed or obj["panel"]!=panel or obj["order"]!=order
                or not 1<=len(obj["tables"])<=8 or not 5<=len(obj["nodes"])<=17):
            raise ValueError("wrong Pooled plan, study or schedule")
        self.setup = _setup(obj["setup"])
        self.order = tuple(order)
        self.workload = "pooled"
        tables = [b64decode(buf,validate=True) for buf in obj["tables"]]
        nodes = obj["nodes"]
        steps = {k:_node(panel,k,row,tables) for k,row in nodes.items()}
        if (any(len(decode(t))!=18 for t in tables) or len(set(tables))!=len(tables) or
                {s.cpt1 for s in steps.values() if s.cpt1}!=set(tables)):
            raise ValueError("unused, duplicate or malformed program")
        if "" not in steps or steps[""].remaining!=840 or sum(len(k)==4 for k in steps)>4:
            raise ValueError("missing root or extra branches")
        for key,step in steps.items():
            if (key and (key[:-1] not in steps or steps[key[:-1]].remaining<step.remaining)
                    or len(key)<4 and not any(key+c in steps for c in "123")):
                raise ValueError("missing or invalid answer prefix")
            if any(steps[key[:i]].coordinate==step.coordinate for i in range(len(key))):
                raise ValueError("repeated physical question")
        self._steps = steps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan",type=Path)
    parser.add_argument("--seed",type=int,required=True)
    parser.add_argument("--panel",choices=PANELS,required=True)
    parser.add_argument("--trusted-layout",action="store_true",required=True)
    parser.add_argument("--sha256",required=True)
    parser.add_argument("--answers",default="")
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    try:
        with args.plan.open("rb") as f:
            plan = Plan(f.read(LIMIT+1),args.sha256,args.seed,args.panel,trusted_layout=True)
        step = plan.step(tuple(map(int,args.answers)))
        if args.out:
            if not step.cpt1:
                raise ValueError("finish one or two replays before exporting")
            if args.out.suffix!=".cpt" or args.out.resolve().is_relative_to(Path(__file__).resolve().parent/"runs"):
                raise ValueError("choose a fresh .cpt path outside the campaign archives")
            with args.out.open("xb") as f:
                f.write(step.cpt1)
        print(json.dumps(dict(seed=args.seed,panel=args.panel,workload=plan.workload,order=plan.order,
                              setup_answers=72,paid_answers=len(args.answers),next_coordinate=step.coordinate,
                              input_word=step.word,device_tick=step.device_tick,remaining=step.remaining,
                              cpt1_sha256=sha256(step.cpt1).hexdigest() if step.cpt1 else None)))
    except (ValueError,KeyError,TypeError,OSError,AttributeError) as exc:
        parser.error(str(exc))


if __name__=="__main__":
    main()
