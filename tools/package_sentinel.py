"""Make or verify four offline ZIPs from a committed V11 tree.

Git writes the archives. Each member is independently read and compared
with its committed blob. The small reader is exercised with Python -S.
"""
from argparse import ArgumentParser
from base64 import b64decode
from hashlib import file_digest, sha1, sha256
from html.parser import HTMLParser
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PLANS = ("examples/v10/prepared-pulse-11004.json","examples/v11/prepared-pulse-27058.json",
         "examples/v11/pooled-blackout-31019.json")
READERS = ("READ-PLANS.md","prepared_replay.py","prepared_sentinel.py","prepared_pooled.py",
           "challenge/__init__.py","challenge/learn.py","counterpoint/__init__.py",
           "counterpoint/events.py","counterpoint/export.py",*PLANS)
COMPACT = ("READ-EVIDENCE.md","VERDICT-v11.md","PROTOCOL-v11.md","configs/freeze-v11.json",
           "configs/sentinel-v11.json","configs/sentinel-policy.json","docs/v11-cohort.md",
           "docs/v11-diagnostic-plan.md","docs/v11-transfer-plan.md","docs/v11-planning.md","docs/v11-audit.md",
           "tools/__init__.py","tools/sentinel_summary.py","runs/v11/receipt.json",
           "tools/pooled_summary.py","tools/pooled_certificates.py","tools/pooled_sensitivity.py",
           "docs/pooled-sensitivity.md","runs/v11-placements.bin.gz","docs/pooled-mixture-plan.md",
           "tools/pooled_mixture.py","tools/pooled_draws.py","runs/pooled-mixture.bin.gz","demo/paired-rates.js",
           "runs/pooled-placements.bin.gz","PROTOCOL-pooled.md","docs/pooled-diagnostics.md",
           "docs/pooled-stability-plan.md","docs/pooled-rate-bound-plan.md","tools/pooled_rate_bound.py",
           "configs/pooled.json","configs/pooled-policy.json","configs/freeze-pooled.json",
           *(f"runs/pooled/{name}" for name in ("receipt.json","start.json","ids.bin","jobs.json",
              "tables.bin","training.json","acquisition.json","setup.json","scores.json.gz",
              "results.json","decisions.json")),
           "runs/v11-arm64.json","runs/v11-x64.json","runs/v11/start.json","runs/v11/ids.bin",
           "runs/v11/reference.cpt","runs/v11/tables.bin","runs/v11/selection.json",
           "runs/v11/inputs.json","runs/v11/scores.json.gz",
           *(f"runs/v11/{suite}-{report}" for suite in ("long","short","double","single")
             for report in ("decision.json","contrast.json.gz")))
PARTS = {"evidence":("COUNTERPOINT-v11-evidence/","-evidence",(*COMPACT,"docs/v11","docs/pooled",
                                                              "examples/v11/replays","examples/v11/paired")),
         "reader":("COUNTERPOINT-v11-reader/","-reader",READERS),
         "demo":("COUNTERPOINT-v11/","-demo",("demo",)),
         "full":("SONAPSE-SUPERMIX-COUNTERPOINT/","",())}


def check(ok,message):
    if not ok:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def expected(rev,paths):
    raw = git("ls-tree","-z","-r",rev,"--",*paths)
    files = {}
    for entry in raw.split(b"\0"):
        if entry:
            meta,path = entry.split(b"\t",1)
            mode,kind,blob = meta.split()
            check(kind==b"blob" and mode in (b"100644",b"100755"),"unexpected git entry")
            files[path.decode("utf-8")] = blob.decode("ascii")
    return files


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = set()

    def handle_starttag(self,tag,attrs):
        for key,value in attrs:
            if key not in ("src","href") or not value:
                continue
            url = urlsplit(value)
            if not (url.scheme or url.netloc) and url.path:
                self.targets.add(url.path)


def check_demo(archive,prefix,files):
    required = {"demo/sentinel-"+name+".js" for name in ("models","data","traces","library")}
    required.update({"demo/sentinel.html","demo/live.html","demo/index.html","demo/paired.html",
                     "demo/paired-data.js","demo/paired.js","demo/paired.css",
                     "demo/paired-rateview.js","demo/paired-rates.js",
                     "demo/paired-replay.js","demo/paired-examples.js","demo/live-engine.js","demo/paired-live.js"})
    check(required<=files.keys(),"missing viewer files")
    count = 0
    for name in files:
        if name.startswith("demo/") and name.endswith(".html"):
            parser = Links()
            parser.feed(archive.read(prefix+name).decode("utf-8"))
            parser.close()
            for target in parser.targets:
                path = str(PurePosixPath(name).parent/target)
                check(path in files,f"{name} refers to missing asset {target}")
                count += 1
    return count


def check_reader(archive,prefix):
    paths = (("prepared_replay",PLANS[0],None,"2211"),
             ("prepared_sentinel",PLANS[1],"inspected","1132"),
             ("prepared_sentinel",PLANS[1],"standard","1122"),
             ("prepared_pooled",PLANS[2],None,"2122"))
    checks = 0
    with TemporaryDirectory() as tmp:
        parent = Path(tmp)/prefix
        for name in READERS:
            path = parent/name
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_bytes(archive.read(prefix+name))
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith("PYTHON")}
        for module,path,setting,answers in paths:
            data = (parent/path).read_bytes()
            item = json.loads(data)
            nodes = item["paths"][setting] if setting else item["nodes"]
            base = [sys.executable,"-B","-S","-m",module,path,"--seed",str(item["seed"]),
                    "--panel",item["panel"],"--trusted-layout","--sha256",sha256(data).hexdigest()]
            if setting:
                base.extend(("--workload",setting))
            for end in range(5):
                seq = answers[:end]
                cmd = base+["--answers",seq]
                next_question,remaining,table = nodes[seq]
                export = parent/f"{module}-{setting}-{end}.cpt"
                if table is not None:
                    cmd.extend(("--out",str(export)))
                reply = json.loads(subprocess.check_output(cmd,cwd=parent,env=env))
                check(reply["paid_answers"]==end and reply["remaining"]==remaining and
                      reply["next_coordinate"]==next_question,"reader diverged")
                if table is not None:
                    raw = b64decode(item["tables"][table])
                    check(len(raw)==476 and export.read_bytes()==raw and
                          reply["cpt1_sha256"]==sha256(raw).hexdigest(),"different physical controller")
                checks += 1
    return checks


def check_evidence(archive,prefix,files):
    check(set(COMPACT)<=files.keys() and "docs/v11/release.json" in files,"missing compact study")
    evidence = json.loads(archive.read(prefix+"docs/v11/release.json"))
    receipt = json.loads(archive.read(prefix+"runs/v11/receipt.json"))
    paired = evidence["paired"]
    pairs = json.loads(archive.read(prefix+"runs/pooled/receipt.json"))["sha256"]
    for file in files:
        pin = evidence["sha256"].get(file)
        if file.startswith("runs/v11/"):
            pin = evidence["receipt"] if file=="runs/v11/receipt.json" else receipt["sha256"][file.removeprefix("runs/v11/")]
        if file.startswith("runs/pooled/"):
            pin = paired["receipt"] if file=="runs/pooled/receipt.json" else pairs[file.removeprefix("runs/pooled/")]
        if pin:
            check(sha256(archive.read(prefix+file)).hexdigest()==pin,"compact digest "+file)
    verified = 0
    with TemporaryDirectory() as tmp:
        parent = Path(tmp)/prefix
        certificate_data = ("docs/v11/ceiling.json","docs/v11/frontier.json","docs/v11/joint.json",
                            "docs/pooled/bounds.json","docs/pooled/certificates.json","docs/pooled/sensitivity.json",
                            "docs/pooled/mixtures.json","docs/pooled/rate-bound.json")
        for name in (*COMPACT,*certificate_data):
            path = parent/name
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_bytes(archive.read(prefix+name))
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith("PYTHON")}
        for peer in ("guarded","local"):
            cmd = [sys.executable,"-B","-S","-m","tools.sentinel_summary","--json","--all",
                   "--peer",peer,"--sha256",evidence["receipt"]]
            rec = json.loads(subprocess.check_output(cmd,cwd=parent,env=env))
            check(rec["checks"]==evidence[peer] and len(rec["rows"])==136,"compact results differ")
            verified += len(rec["rows"])
        cmd = [sys.executable,"-B","-S","-m","tools.pooled_summary","--json","--overlap",
               "--sha256",paired["receipt"]]
        rec = json.loads(subprocess.check_output(cmd,cwd=parent,env=env))
        check(rec["checks"]==paired["checks"] and len(rec["rows"])==256 and
              rec["overlap"]==paired["overlap"],"compact follow-up differs")
        verified += len(rec["rows"])
        for name in ("pooled_certificates","pooled_sensitivity","pooled_rate_bound"):
            cmd = [sys.executable,"-B","-S","-m","tools."+name]
            subprocess.run(cmd,cwd=parent,env=env,check=True)
        cmd = [sys.executable,"-B","-S","-m","tools.pooled_mixture","--verify"]
        subprocess.run(cmd,cwd=parent,env=env,check=True,stdout=subprocess.DEVNULL)
    return verified


def verify(path,rev,part):
    prefix,_,paths = PARTS[part]
    members = expected(rev,paths)
    if part=="reader":
        check(set(members)==set(READERS),"missing reader assets")
    if part=="full":
        check({"runs/v11/receipt.json","docs/v11/inputs.json","docs/v11/audit.json",
               "runs/v11-arm64.json","runs/v11-x64.json","VERDICT-v11.md","runs/pooled/receipt.json",
               "docs/pooled/buyers.json","docs/pooled/arm64.json","docs/pooled/x64.json"}<=members.keys(),
              "incomplete study")
    visited = set()
    total = 0
    result = dict(revision=rev,part=part,files=len(members))
    with ZipFile(path) as archive:
        check(archive.comment.decode("ascii")==rev,"wrong archive commit")
        for entry in archive.infolist():
            name = entry.filename
            check(name.startswith(prefix) and ".." not in PurePosixPath(name).parts and
                  "\\" not in name and ":" not in name,"unexpected archive path")
            if entry.is_dir():
                continue
            name = name[len(prefix):]
            check(name in members and name not in visited,"extra or duplicate file "+name)
            visited.add(name)
            h = sha1(f"blob {entry.file_size}\0".encode("ascii"),usedforsecurity=False)
            with archive.open(entry) as stream:
                while chunk:=stream.read(1<<20):
                    h.update(chunk)
                    total += len(chunk)
            check(h.hexdigest()==members[name],"member mismatch "+name)
            if len(visited)%20000==0:
                print("Read",len(visited),"of",len(members),"members",flush=True)
        check(visited==members.keys(),"missing files")
        if part=="evidence":
            result["checked_comparisons"] = check_evidence(archive,prefix,members)
        if part=="reader":
            result["checked_prefixes"] = check_reader(archive,prefix)
        if part=="demo":
            result["local_links"] = check_demo(archive,prefix,members)
    with path.open("rb") as f:
        result.update(uncompressed=total,bytes=path.stat().st_size,sha256=file_digest(f,"sha256").hexdigest())
    return result


def package(out,rev,part,verify_only):
    prefix,suffix,paths = PARTS[part]
    path = out/f"COUNTERPOINT-v11{suffix}.zip"
    pin = path.with_suffix(".sha256")
    if not verify_only:
        check(not path.exists() and not pin.exists(),"choose a fresh output directory for "+part)
        out.mkdir(exist_ok=True,parents=True)
        with TemporaryDirectory(dir=out) as tmp:
            target = Path(tmp)/path.name
            print("Creating",part,rev,flush=True)
            git("archive","--format=zip","--prefix="+prefix,"--output="+str(target),rev,"--",*paths)
            result = verify(target,rev,part)
            target.rename(path)
        with pin.open("x",encoding="ascii",newline="\n") as f:
            f.write(result["sha256"]+"  "+path.name+"\n")
    else:
        result = verify(path,rev,part)
    check(pin.read_text(encoding="ascii")==result["sha256"]+"  "+path.name+"\n","wrong sidecar")
    print(json.dumps(result),flush=True)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=ROOT/"dist")
    parser.add_argument("--part",choices=(*PARTS,"all"),default="all")
    parser.add_argument("--revision",default="HEAD")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    revision = git("rev-parse","--verify","--end-of-options",args.revision+"^{commit}").decode().strip()
    for label in PARTS if args.part=="all" else (args.part,):
        package(args.out.resolve(),revision,label,args.verify)
