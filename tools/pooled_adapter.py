"""Compare the shared API with every pilot seed and both ends of every test block."""
from argparse import ArgumentParser
from gzip import decompress
from hashlib import sha256
import json
from pathlib import Path
from struct import Struct

from challenge.learn import probe_word
from counterpoint.io import digest,read,ROOT
from sentinel.training import normalize,bindings
from tools.sentinel_summary import require
import targeted_replay

RECORD = Struct("<"+"4BH"*4+"BB")
ALIASES = {"targeted":"pooled","inspected":"targeted","standard":"standard",
           "guarded":"guarded","local":"local","mean":"mean","balanced":"balanced"}


def confirm(seed,panel,records,setup,tables,budgets=(1,2),names=None):
    """Use only recorded answers, checking that each request is the next one paid for."""
    registered = tuple(ALIASES)
    called = registered if names is None else tuple(names)
    block = {key:RECORD.unpack_from(records,RECORD.size*i) for i,key in enumerate(registered)}
    queue = [block[key][5*i:5*i+5] for key in called for i in range(2*max(budgets))]
    anchors,reads = [],[]
    def anchor(word):
        request,answer = setup[len(anchors)]
        require(list(word)==request,"different setup")
        anchors.append(answer)
        return answer
    def device(q):
        s,e,j,y,_ = queue[len(reads)]
        require(q==(s,e,j),"different charged question")
        reads.append(q)
        return y
    models,log = targeted_replay.fit(anchor,device,seed,budgets,panel,
                          None if names==("targeted",) else called,workload="pooled",trusted_layout=True)
    require(log["common"]==setup and len(anchors)==72 and len(reads)==len(queue),
            "different number of calls")
    require(list(log["arms"])==list(called) and set(models)==set(budgets) and
            log["registered_arms"]=={a:ALIASES[a] for a in called},"buyer labelling")
    key = tuple(bindings(seed,panel))
    codes = bytearray()
    for a in called:
        row = block[a]
        arm = log["arms"][a]
        require(len(arm["order"])==2*max(budgets) and arm["remaining"][0]==840,"wrong path")
        for i in range(2*max(budgets)):
            s,e,j,y,left = row[5*i:5*i+5]
            require(arm["order"][i]==[s,e,j] and arm["remaining"][i+1]==left and
                    arm["labels"][i]==[list(probe_word((s,e),j)),y],"incorrect prefix")
        for b in budgets:
            index = row[19+b]
            blob = normalize(tuple(map(tuple,models[b][a])),key)
            require(blob==tables[476*index:476*(index+1)],"different deployed bytes")
            codes.append(index)
    return codes


def audit(run):
    seal = read(run/"receipt.json")["sha256"]
    def source(name):
        raw = (run/name).read_bytes()
        require(sha256(raw).hexdigest()==seal[name],"invalid file "+name)
        return raw
    header = json.loads(source("start.json"))
    info = json.loads(source("training.json"))
    tables = source("tables.bin")
    setup = json.loads(source("setup.json"))
    require(info["arms"]==list(ALIASES.values()) and info["panels"]==["pulse","blackout"]
            and info["width"]==RECORD.size and info["block"]==256,"incompatible log")
    size = RECORD.size*len(ALIASES)
    checked = 0
    cumulative = sha256()
    indices = range(256) if header["mode"]=="development" else (0,255)
    for i,start in enumerate(info["blocks"]):
        block = decompress(source(f"answers/{start}.bin.gz"))
        for j in indices:
            for k,panel in enumerate(info["panels"]):
                offset = size*(j*2+k)
                raw = block[offset:offset+size]
                codes = confirm(int(start)+j,panel,raw,setup,tables)
                one = confirm(int(start)+j,panel,raw,setup,tables,(1,),("targeted",))
                require(codes[:1]==one,"prefix differs")
                cumulative.update(codes)
                checked += 1
        if i%64==63:
            print("Checked",i+1,"blocks in",run.name,flush=True)
    return dict(receipt=digest(run/"receipt.json"),panels=checked,devices=checked//2,
                blocks=len(info["blocks"]),assignments=14*checked,questions=28*checked,
                standalone_first_arms=checked,standalone_questions=2*checked,
                assignments_sha256=cumulative.hexdigest())


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    report = dict(adapter=digest(ROOT/"targeted_replay.py"),checker=digest(Path(__file__)),
                  pilot=audit(ROOT/"runs/pooled-dev"),followup=audit(ROOT/"runs/pooled"))
    if args.out:
        require(not args.out.resolve().is_relative_to(ROOT/"runs"),"protect sealed runs")
        with args.out.open("x",encoding="utf-8",newline="\n") as f:
            json.dump(report,f,indent=2)
            f.write("\n")
    else:
        require(report==read(ROOT/"docs/pooled/adapter.json"),"adapter replay differs")
    print("Checked",report["pilot"]["devices"],"pilot devices and",report["followup"]["devices"],
          "held-out devices at both budgets")
