"""Extract any matched pair and its two Live files, using only the Python standard library."""
from argparse import ArgumentParser
import csv
import gzip
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
from struct import Struct
from tempfile import TemporaryDirectory

from challenge.domain import ACTIONS, EVENTS, RESET
from challenge.learn import probe_word
from counterpoint.export import decode
from tools.pooled_summary import BUYERS, PEERS, PRIMARY, SUITES, require

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT/"runs/pooled"
CELLS = {a:b for length,checked in (("double","long"),("single","short"))
         for a,b in zip(SUITES[length],SUITES[checked],strict=True)}
RECORD = Struct("<"+"4BH"*4+"BB")
RESULT = Struct("<HH")


def digest(blob):
    return sha256(blob).hexdigest()


def formatted(obj):
    return (json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode("utf-8")


def read_case(blob,cell,index):
    """Seek by uncompressed object boundaries in the sealed flat JSON array."""
    with gzip.GzipFile(fileobj=BytesIO(blob)) as stream:
        require(stream.read(1)==b"[","unexpected input format")
        start = 0
        pending = b""
        while True:
            part = stream.read(1<<17)
            pending += part
            count = pending.count(b"},")
            if index<start+count or not part:
                step = index-start
                require(0<=step<=count,"case index outside archive")
                line = pending.split(b"},",step+1)[step]
                row = json.loads(line+b"}" if step<count else line.rstrip()[:-1])
                require(row["cell"]==cell and row["index"]==index and len(row["words"])==2,
                        "incorrect pair in study")
                return row["words"]
            start += count
            pending = pending[pending.rfind(b"},")+2:] if count else pending
            require(len(pending)<65536,"unrecognized input record")


def trials(block,ids,index,panel,budget,arms):
    """Report only the requested prefix, even though the archive stores four purchases."""
    result = {}
    for a in arms:
        slot = panel*7+BUYERS.index(a)
        row = RECORD.unpack_from(block,RECORD.size*((index%256)*14+slot))
        program = row[19+budget]
        require(program<24 and program==ids[28*index+14*panel+7*(budget-1)+BUYERS.index(a)],
                "deployment and purchase disagree")
        queries = []
        seen = set()
        last = 840
        for k in range(2*budget):
            s,e,j,y,n = row[5*k:5*k+5]
            require(s<18 and e<9 and j<3 and y in (1,2,3) and (s,e,j) not in seen and 0<n<=last,
                    "invalid purchase record")
            word = probe_word((s,e),j)
            queries.append(dict(coordinate=[s,e,j],physical=list(word),
                                word=[EVENTS[v] for v in word],answer=ACTIONS[y],remaining=n))
            seen.add((s,e,j))
            last = n
        result[a] = dict(program=program,paid=queries)
    return result


def play(cell,words,programs,bank,observed,n,index,log):
    """Recompute both full histories and validate all terminal actions and first errors."""
    require(len(words)==2 and 1<=len(words[0])==len(words[1])<=279 and
            9<=words[0][-1]==words[1][-1]<=11 and len(observed)==24*n*8,"bad pair")
    first = {}
    for arm,program in programs.items():
        table = decode(bank[arm])
        first[arm] = []
        for side,word in enumerate(words):
            state = 0
            miss = 65535
            for tick,event in enumerate(word):
                require(type(event) is int and 0<=event<=12,"invalid input")
                after,y = table[state][event]
                if arm=="reference":
                    log[side].append([cell,side+1,tick+1,EVENTS[event]])
                elif y!=log[side][tick][6] and miss==65535:
                    miss = tick
                log[side][tick].extend((state,after,y))
                state = after
            pointer = ((program*n+index)*2+side)*RESULT.size
            require((y,miss)==RESULT.unpack_from(observed,pointer),"terminal or first error mismatch")
            first[arm].append(None if miss==65535 else miss+1)
    return first


def extract(run,seed,panel,budget,buyer,peer,family,number,pin=None):
    sealed = (run/"receipt.json").read_bytes()
    receipt = digest(sealed)
    require(pin is None or pin==receipt,"receipt digest mismatch")
    entries = json.loads(sealed)["sha256"]
    used = {}
    def get(key):
        result = (run/key).read_bytes()
        used[key] = digest(result)
        require(used[key]==entries[key],"unmatched "+key)
        return result
    start = json.loads(get("start.json"))
    cfg = start["config"]
    first,n,m = (cfg[k] for k in ("first","seeds","pairs_per_family"))
    require(panel in PRIMARY and buyer in BUYERS and buyer not in PEERS and peer in PEERS and
            family in CELLS and type(seed) is int and first<=seed<first+n and
            type(number) is int and 1<=number<=m and type(budget) is int and budget in (1,2),
            "invalid seed, panel, budget, buyer, peer, family or one-based pair number")
    require(start["mode"] in ("locked","development") and n>=256 and n%256==0,
            "unexpected study mode or size")
    setup = get("setup.json")
    require(len(json.loads(setup))==72,"incorrect setup count")
    training = json.loads(get("training.json"))
    require(tuple(training["panels"])==PRIMARY and tuple(training["arms"])==BUYERS and
            training["block"]==256 and training["width"]==RECORD.size,"unexpected training layout")
    ids,controllers = get("ids.bin"),get("tables.bin")
    require(len(ids)==n*28 and len(controllers)==24*476,"wrong archive dimensions")
    block = gzip.decompress(get(f"answers/{first+(seed-first)//256*256}.bin.gz"))
    require(len(block)==256*14*RECORD.size,"short purchase block")
    info = trials(block,ids,seed-first,PRIMARY.index(panel),budget,(buyer,peer))
    programs = {"reference":0,**{a:item["program"] for a,item in info.items()}}
    bank = {a:controllers[476*k:476*(k+1)] for a,k in programs.items()}
    index = number-1
    length = "single" if family in SUITES["single"] else "double"
    checked = CELLS[family]
    live = f"demo/live.html?study=paired&buyer={buyer}&length={length}#v11={seed},{budget},{peer},{panel}"
    proof = dict(format="counterpoint.paired.case.v1",receipt=receipt,mode=start["mode"],seed=seed,
                 panel=panel,budget=budget,buyer=buyer,peer=peer,pair=number,family=family,checked=checked,
                 setup_answers=72,buyers=info,actions=ACTIONS,events=EVENTS,live=live,versions={},
                 questions="Physical input bytes and recorded device answers. Names denote socket labels.",
                 tables="Canonical scoring coordinates, for use with the two saved job versions.")
    trace = StringIO()
    writer = csv.writer(trace,lineterminator="\n")
    writer.writerow(["family","member","tick","event"]+
                    [f"{a}_{k}" for a in programs for k in ("before","after","action")])
    output = {a+".cpt":blob for a,blob in bank.items()}
    output["setup.json"] = setup
    for version,cell in (("original",family),("inspected",checked)):
        words = read_case(get(f"inputs/{cell}.json.gz"),cell,index)
        if version=="original":
            original = words
        else:
            for x,y in zip(original,words,strict=True):
                parts = bytes(y).split(bytes([RESET]))
                require(len(parts)==(4 if length=="double" else 3) and
                        bytes([RESET]).join(parts[:-3]+parts[-1:])==bytes(x),"different underlying job")
        log = ([],[])
        errors = play(cell,words,programs,bank,gzip.decompress(get(f"cases/{cell}.bin.gz")),m,index,log)
        for side in log:
            for row in side:
                row[6::3] = [ACTIONS[y] for y in row[6::3]]
                writer.writerow(row)
        cursor = min((t for pair in errors.values() for t in pair if t),default=len(words[0]))
        proof["versions"][version] = dict(cell=cell,ticks=len(words[0]),first_errors=errors,
                                          open_at=cursor)
        output[version+".json"] = formatted(dict(format="counterpoint.live.v11",receipt=receipt,
                    workload="paired-"+buyer,seed=str(seed),panel=panel,budget=str(budget),peer=peer,
                    stream=0,number=number,tick=cursor-1,words=words,
                    tables={"reference":list(bank["reference"]),"targeted":list(bank[buyer]),
                            peer:list(bank[peer])}))
    output["steps.csv"] = trace.getvalue().encode("ascii")
    proof["source"] = used
    proof["sha256"] = {k:digest(v) for k,v in output.items()}
    output["record.json"] = formatted(proof)
    return output


def persist(files,folder,verify=False,run=RUN):
    """Require a new directory or compare every expected member without writing."""
    require(not folder.is_symlink(),"refusing a linked directory")
    if verify:
        require(folder.is_dir() and {p.name for p in folder.iterdir()}==set(files),"wrong file set")
        for name,blob in files.items():
            path = folder/name
            require(path.is_file() and not path.is_symlink() and path.read_bytes()==blob,
                    "different export "+name)
        return
    target = folder.resolve()
    require(not target.is_relative_to((ROOT/"runs").resolve()) and
            not target.is_relative_to(run.resolve()),"refusing output in a study")
    require(not target.exists(),"choose a new folder, or use --verify")
    target.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as temp:
        draft = Path(temp)/"pair"
        draft.mkdir()
        for name,data in files.items():
            (draft/name).write_bytes(data)
        require(not target.exists() and not target.is_symlink(),"target already exists")
        draft.rename(target)


def main(args=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=RUN)
    parser.add_argument("--sha256",help="expected SHA-256 of receipt.json")
    parser.add_argument("--seed",type=int,required=True)
    parser.add_argument("--panel",choices=PRIMARY,required=True)
    parser.add_argument("--budget",type=int,choices=(1,2),required=True)
    parser.add_argument("--family",choices=tuple(CELLS),required=True,help="original family name")
    parser.add_argument("--pair",type=int,required=True,help="one-based index in that family")
    parser.add_argument("--buyer",choices=[a for a in BUYERS if a not in PEERS],default="targeted")
    parser.add_argument("--peer",choices=PEERS,default="guarded")
    parser.add_argument("--out",type=Path,help="new folder to create, or existing folder with --verify")
    parser.add_argument("--verify",action="store_true",help="compare an export with the sealed archive")
    opt = parser.parse_args(args)
    if opt.verify and opt.out is None:
        parser.error("--verify needs --out")
    try:
        files = extract(opt.run,opt.seed,opt.panel,opt.budget,opt.buyer,opt.peer,
                        opt.family,opt.pair,opt.sha256)
        if opt.out is not None:
            persist(files,opt.out,opt.verify,opt.run)
    except (ValueError,OSError,KeyError,TypeError,IndexError,EOFError) as e:
        parser.error(str(e))
    doc = json.loads(files["record.json"])
    print(doc["mode"],doc["receipt"])
    print(opt.panel,opt.seed,"budget",opt.budget,"pair",opt.pair)
    for v in doc["versions"].values():
        print(f'{v["cell"]} ({v["ticks"]} ticks)')
        for a in (opt.buyer,opt.peer):
            first = v["first_errors"][a]
            print(f"  {a}  "+", ".join("pass" if t is None else f"first error at {t}" for t in first))
    print(doc["live"])
    if opt.out is not None:
        print("Verified" if opt.verify else "Exported",len(files),"files in",opt.out)


if __name__=="__main__":
    main()
