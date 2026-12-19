"""Export an exact V7 paired history, controller bytes and charged probes."""
import argparse
import csv
from pathlib import Path

from challenge import domain
from counterpoint.io import digest, read, save, unpack, write
from frontier.campaign import WIDTH, check
from prism.cohort import CELLS, PRIMARY
from tools.horizon_export import marked
from prism.replay import schedule, windows
from tools.pinpoint_export import Cases as PriorCases


def offers(panel, seed, arms):
    """Menu size at each purchase, removing only this method's spent coordinates."""
    sequence = windows(int(seed),panel)
    # Many phases offer exactly the same menu object.
    lookup = {key:frozenset(group) for key,group in {id(q):q for q in sequence}.items()}
    menu = [lookup[id(group)] for group in sequence]
    remaining = {}
    for method, record in arms.items():
        used = set()
        sizes = []
        for q,available in zip(record["order"],menu,strict=True):
            q = tuple(q)
            if q in used or q not in available:
                raise ValueError("repeated or unavailable question")
            sizes.append(len(available) - len(used & available))
            used.add(q)
        remaining[method] = sizes
    return remaining


def write_files(out,payload,log):
    # The bracketed position is ambiguous from a raw event string alone.
    # Recover it from the scheduled coordinates, including the shared screen.
    _, initial = schedule(int(payload["seed"]),payload["panel"])
    common = [None]*72 + list(initial)
    sizes = offers(payload["panel"],payload["seed"],log["arms"])
    if len(common) != len(log["common"]):
        raise ValueError("unexpected shared device schedule")
    rows = [["method","label_call","phase","input_ticks","input","terminal_answer",
             "annotated_input","device_tick","canonical_binding","eligible_questions"]]
    methods = ("targeted",payload["peer"])
    paid = 2*int(payload["budget"])
    for method in methods:
        arm = log["arms"][method]
        labels = log["common"] + arm["labels"][:paid]
        coords = common + arm["order"][:paid]
        for i,((word,y),coord) in enumerate(zip(labels,coords,strict=True),1):
            raw = " ".join(domain.EVENTS[x] for x in word)
            description = marked(word,coord,log["bindings"]) if coord else [raw,"",""]
            phase = "common" if i <= len(common) else "replay"
            count = sizes[method][i-len(common)-1] if phase=="replay" else ""
            rows.append([method,i,phase,len(word),raw,domain.ACTIONS[y],*description,count])
    save(out/"pair.json",payload)
    for method in methods:
        write(out/(method+".cpt"),bytes(payload["tables"][method]))
    with (out/"questions.csv").open("w",encoding="utf-8",newline="") as file:
        csv.writer(file,lineterminator="\n").writerows(rows)


class Cases(PriorCases):
    def __init__(self, run):
        self.root = run
        check(run)
        start = read(run/"start.json")
        self.cfg = start["config"]
        if start["mode"] != "locked" or self.cfg["version"] != 7:
            raise ValueError("expected a sealed V7 test")
        self.receipt = digest(run/"receipt.json")
        self.models = read(run/"ids.json")
        raw = (run/"tables.bin").read_bytes()
        self.tables = [raw[i:i+WIDTH] for i in range(0,len(raw),WIDTH)]
        self.reference = (run/"reference.cpt").read_bytes()
        self.size = self.cfg["locked"]["n"]
        self.groups = unpack(run/"locked.json.gz")
        self.records = {}

    def bounds(self,cell):
        if cell=="primary":
            return CELLS.index(PRIMARY[0])*self.size,len(self.groups)
        start = CELLS.index(cell)*self.size
        return start,start+self.size

    def pair(self,panel,s,b,peer,index):
        payload = super().pair(panel,s,b,peer,index)
        payload["format"] = "counterpoint.live.v7"
        return payload


def export(run,out,panel,seed,budget,peer,cell,pair=1,find=None):
    if out.resolve().is_relative_to(run.resolve()) or (out.exists() and any(out.iterdir())):
        raise ValueError("need empty output outside the campaign")
    cases = Cases(run)
    ids = cases.ids(panel,seed,budget,peer)
    cases.load(ids)
    start,end = cases.bounds(cell)
    if find:
        if find not in ("win","loss"):
            raise ValueError("expected win or loss")
        index = cases.reversal(ids,find,cell)
        if index is None:
            raise ValueError(f"no clean-pair {find} vs {peer} at these settings")
    else:
        if not 1<=pair<=end-start:
            raise ValueError("pair outside selected group")
        index = start+pair-1
    payload = cases.pair(panel,seed,budget,peer,index)
    log = unpack(run/str(seed)/"labels.json.gz")[panel]
    write_files(out,payload,log)
    return payload


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,default=Path("runs/v7"))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--panel",default="scan")
    p.add_argument("--seed",type=int,default=50001)
    p.add_argument("--budget",type=int,default=1)
    p.add_argument("--peer",default="peak")
    p.add_argument("--cell",choices=(*CELLS,"primary"),default="primary")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--pair",type=int,default=1,help="one-based index inside chosen group")
    source.add_argument("--find",choices=("win","loss"))
    args = p.parse_args()
    result = export(**vars(args))
    print("Pair",result["number"],"at tick",result["tick"]+1,"in",args.out)
