"""Export an exact V5 paired history, controller bytes and charged probes."""
import argparse
import gzip
from pathlib import Path

import numpy as np

from counterpoint.io import digest, read, unpack
from frontier.campaign import WIDTH, check
from pinpoint.cohort import CELLS, PRIMARY
from tools.focus_export import write_files


class Cases:
    def __init__(self, run):
        self.root = run
        check(run)
        start = read(run/"start.json")
        self.cfg = start["config"]
        if start["mode"] != "locked" or self.cfg["version"] != 5:
            raise ValueError("expected a sealed V5 test")
        self.receipt = digest(run/"receipt.json")
        self.models = read(run/"ids.json")
        raw = (run/"tables.bin").read_bytes()
        self.tables = [raw[i:i+WIDTH] for i in range(0,len(raw),WIDTH)]
        self.reference = (run/"reference.cpt").read_bytes()
        self.size = self.cfg["locked"]["n"]
        self.groups = unpack(run/"locked.json.gz")
        self.records = {}

    def load(self, wanted):
        # Sequential pass over only the needed IDs bounds uncompressed data in RAM.
        stride = len(self.groups)*4
        with gzip.open(self.root/"cases.gz","rb") as archive:
            for idx in sorted(set(wanted)-self.records.keys()):
                if not 0 <= idx < len(self.tables):
                    raise ValueError("invalid table ID")
                archive.seek(idx*stride)
                buf = archive.read(stride)
                if len(buf) != stride:
                    raise ValueError("short case data")
                self.records[idx] = np.frombuffer(buf,dtype=np.int8).reshape(-1,2,2)

    def ids(self,panel,s,b,peer):
        if peer=="targeted":
            raise ValueError("need two distinct methods")
        try:
            row = self.models[panel][str(s)][str(b)]
            return row["targeted"],row[peer]
        except KeyError as exc:
            raise ValueError("unknown panel, seed, budget or comparator") from exc

    def bounds(self,cell):
        if cell=="primary":
            return CELLS.index(PRIMARY[0])*self.size,len(self.groups)
        start = CELLS.index(cell)*self.size
        return start,start+self.size

    def reversal(self,ids,direction,cell="primary"):
        start,end = self.bounds(cell)
        a,b = [(self.records[i][start:end,:,1]==-1).all(1) for i in ids]
        hits = np.flatnonzero((a & ~b) if direction=="win" else (b & ~a))
        return start+int(hits[0]) if len(hits) else None

    def pair(self,panel,s,b,peer,index):
        first,second = self.ids(panel,s,b,peer)
        errors = [int(t) for i in (first,second) for t in self.records[i][index,:,1] if t>=0]
        words = self.groups[index]["words"]
        tables = {"reference":list(self.reference),"targeted":list(self.tables[first]),
                  peer:list(self.tables[second])}
        return dict(format="counterpoint.live.v5",panel=panel,receipt=self.receipt,seed=str(s),
                    budget=str(b),peer=peer,number=index+1,stream=0,words=words,
                    tick=min(errors,default=len(words[0])-1),tables=tables)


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
    p.add_argument("--run",type=Path,default=Path("runs/v5"))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--panel",choices=("standard","lean"),default="standard")
    p.add_argument("--seed",type=int,default=30001)
    p.add_argument("--budget",type=int,default=1)
    p.add_argument("--peer",default="matched")
    p.add_argument("--cell",choices=(*CELLS,"primary"),default="primary")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--pair",type=int,default=1,help="one-based index inside chosen group")
    source.add_argument("--find",choices=("win","loss"))
    args = p.parse_args()
    result = export(**vars(args))
    print("Pair",result["number"],"at tick",result["tick"]+1,"in",args.out)
