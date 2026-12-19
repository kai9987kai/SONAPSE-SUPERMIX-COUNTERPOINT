"""Export the public V10 practice inputs without any device labels."""
import gzip
from hashlib import sha256

from balance import practice, replay
from counterpoint.io import ROOT, unpack, write


def raw_bank(folder):
    labels = unpack(folder/"labels.json.gz")["pulse"]["common"]
    groups = list(zip(*[iter(y for _,y in labels)]*4,strict=True))
    sig = tuple(r[:3] for r in groups)
    actions = tuple((a,b,x) for a,b,_,x in groups)
    world = replay.space(sig)
    identity = replay.roles(world,sig)[replay.PORTS]
    tables = world.compile(identity.bit_length()-1,sig,actions)
    return b"".join(bytes([len(w)])+w for pair in practice.practice(tables) for w in pair)


if __name__=="__main__":
    path = ROOT/"data/v10-practice.bin.gz"
    raw = raw_bank(ROOT/"runs/v10-dev/11001")
    if path.exists():
        if gzip.decompress(path.read_bytes())!=raw:
            raise ValueError("practice inputs changed")
    else:
        write(path,gzip.compress(raw,compresslevel=8,mtime=0))
    print(path.name,len(raw),sha256(raw).hexdigest())
