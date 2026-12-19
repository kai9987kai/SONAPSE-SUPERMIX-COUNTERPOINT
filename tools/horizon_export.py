"""Export an exact V6 paired history, controller bytes and charged probes."""
import argparse
import csv
from pathlib import Path
from random import Random

from challenge import domain
from challenge.learn import ACCESS, TREE, probe_word
from counterpoint.io import digest, read, save, unpack, write
from frontier.campaign import WIDTH, check
from horizon.cohort import CELLS, PRIMARY
from tools.focus_export import write_files as ordinary_export
from tools.pinpoint_export import Cases as PriorCases


DEVICE_PANELS = {"calibration","shuffled","cold"}


def marked(word,coordinate,bindings):
    """Describe a device query in the exported audit, after acquisition."""
    s,e,j = coordinate
    if tuple(word) != probe_word((s,e),j):
        raise ValueError("device question does not match its coordinate")
    k = len(ACCESS[s])
    names = [domain.EVENTS[x] for x in word]
    names[k] = "[" + names[k] + "]"
    return " ".join(names),k+1,domain.EVENTS[bindings[e]]


def write_files(out,payload,log):
    if payload["panel"] not in DEVICE_PANELS:
        return ordinary_export(out,payload,log)
    # Reconstruct the common device coordinates explicitly. A suffix ending
    # in QUERY_A could be either a direct read or the longer flag probe.
    rng = Random(int(payload["seed"]))
    common = [None]*72
    if payload["panel"] != "cold":
        for e in range(9):
            s = rng.choice([s for s in range(len(ACCESS)) if e==4 or (s,e) not in TREE])
            common.append((s,e,rng.randrange(3)))
    if len(common) != len(log["common"]):
        raise ValueError("unexpected shared device schedule")
    rows = [["method","label_call","phase","input_ticks","input","terminal_answer",
             "annotated_input","device_tick","canonical_binding"]]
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
            rows.append([method,i,phase,len(word),raw,domain.ACTIONS[y],*description])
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
        if start["mode"] != "locked" or self.cfg["version"] != 6:
            raise ValueError("expected a sealed V6 test")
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
        payload["format"] = "counterpoint.live.v6"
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
    p.add_argument("--run",type=Path,default=Path("runs/v6"))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--panel",default="calibration")
    p.add_argument("--seed",type=int,default=40001)
    p.add_argument("--budget",type=int,default=1)
    p.add_argument("--peer",default="entropy")
    p.add_argument("--cell",choices=(*CELLS,"primary"),default="primary")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--pair",type=int,default=1,help="one-based index inside chosen group")
    source.add_argument("--find",choices=("win","loss"))
    args = p.parse_args()
    result = export(**vars(args))
    print("Pair",result["number"],"at tick",result["tick"]+1,"in",args.out)
