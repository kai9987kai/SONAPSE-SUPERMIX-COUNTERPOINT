"""Compact, independently reconstructible histories and controller receipts."""
import gzip
from hashlib import sha256
import json

import numpy as np

from counterpoint.io import ROOT,digest,read,write,packed,unpack
from frontier.campaign import bind, require
from . import cohort


def match(path,value,verify):
    if verify or path.exists():
        require(path.read_bytes()==value,"different bytes in "+str(path))
    else:
        write(path,value)


def bundle(path,value,verify):
    if verify or path.exists():
        require(unpack(path)==value,"different record in "+str(path))
    else:
        write(path,packed(value))


def old_groups(path):
    """Read the existing minified JSON arrays in bounded blocks."""
    decoder = json.JSONDecoder()
    with gzip.open(path,"rt",encoding="utf8") as f:
        if f.read(1)!="[":
            raise ValueError("expected an array")
        tail = ""
        while True:
            block = f.read(1048576)
            data = tail+block
            offset = 0
            while offset<len(data):
                if data[offset]=="]":
                    require(not (data[offset+1:]+f.read()).strip(),"trailing archive bytes")
                    return
                if data[offset]==",":
                    offset += 1
                    continue
                try:
                    group,end = decoder.raw_decode(data,offset)
                except json.JSONDecodeError:
                    break
                yield group
                offset = end
            tail = data[offset:]
            require(block and len(tail)<65536,"truncated JSON record")


class HistoryIndex:
    """Hash exact event bytes. A collision rejects a history, never admits a repeat."""
    def __init__(self):
        self.old = bytearray()
        self.new = bytearray()

    def previous(self):
        for v in range(2,11):
            root = ROOT/f"runs/v{v}"
            hashes = read(root/"receipt.json")["sha256"]
            for split in ("development","validation","locked"):
                path = root/(split+".json.gz")
                require(digest(path)==hashes[path.name],"modified past corpus")
                for g in old_groups(path):
                    words = g["words"]
                    if v==10:
                        words = [*words,*cohort.pieces(g)]
                    for word in words:
                        self.old.extend(sha256(bytes(word)).digest())

    def rehearsal(self,words):
        for word in words:
            self.old.extend(sha256(word).digest())

    def register(self,groups):
        for g in groups:
            for w in (*g["words"],*cohort.pieces(g)):
                if len(w)<=7:
                    raise ValueError("possible overlap with training")
                self.new.extend(sha256(bytes(w)).digest())

    def check(self):
        old = np.frombuffer(self.old,dtype="V32")
        fresh = np.frombuffer(self.new,dtype="V32")
        old.sort()
        fresh.sort()
        require(not np.any(fresh[1:]==fresh[:-1]),"duplicate word or job")
        for start in range(0,len(fresh),32768):
            batch = fresh[start:start+32768]
            pos = old.searchsorted(batch)
            keep = pos<len(old)
            require(not np.any(old[pos[keep]]==batch[keep]),"previously used word or job")
        return dict(prior_entries=len(old),fresh_distinct=len(fresh),
                    sha256=sha256(fresh).hexdigest())


def names(cfg,development=False):
    """Return the order of the independent input and scoring shards."""
    if development:
        yield "pilot-history",None,f"pilot/{cfg['development']['key']}",cfg["development"]["n"]
        for cell in cohort.INSPECTED:
            yield "pilot-"+cell,cell,cfg["development"]["key"],cfg["development"]["n"]
        return
    s = cfg["locked"]
    for i in range(s["history_blocks"]):
        yield f"prior-{i}",None,f"v11/{s['key']}/prior/{i}",s["history_n"]
    for cell in cohort.INSPECTED:
        for i in range(s["crossings"]):
            yield f"{cell}-{i}",cell,f"v11/{s['key']}/inspected/{i}",cohort.CROSSING


def reproduce(spec):
    name,cell,key,n = spec
    split = name if name in ("development","validation") else "locked"
    if cell is None:
        rows = cohort.v10.generate(split,key,n)
        audit = cohort.v10.audit(rows,split,n)
    else:
        rows = [cohort.draw(key,cell,i) for i in range(n)]
        audit = cohort.audit(rows,cell,n)
    return rows,audit


def exclude_pilot(cfg,history):
    """Independently reconstruct pilot tasks, including their constituent jobs."""
    dev = cfg["development"]
    for spec in [("development",None,dev["key"],dev["n"]),*names(cfg,True)]:
        rows,_ = reproduce(spec)
        history.rehearsal(bytes(w) for g in rows for w in (*g["words"],*cohort.pieces(g)))


def obtain(out,spec,verify,history):
    name = spec[0]
    path = out/"inputs"/(name+".json.gz")
    record = out/"inputs"/(name+".audit.json")
    rows,audit = reproduce(spec)
    require(verify or path.exists() or not record.exists(),"missing cohort")
    bundle(path,rows,verify)
    history.register(rows)
    bind(record,audit,verify)
    return rows,audit
