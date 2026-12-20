"""Offline V11 integrity check with Python's standard library.

Run with --full to read every locked file. This checks provenance and totals,
not the calculations that produced them. Use sentinel verify for a fresh run.
"""
from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path

from tools.sentinel_summary import require, summarize

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT/"runs/v11"
DOCS = ROOT/"docs/v11"
INDEX = DOCS/"release.json"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def pin(path,expected):
    require(digest(path)==expected,f"digest mismatch on {path}")


def check_archive(root):
    """A receipt never includes itself. Reject extra, absent and modified files."""
    receipt = root/"receipt.json"
    expected = read(receipt)["sha256"]
    actual = {p.relative_to(root).as_posix():p for p in root.rglob("*") if p.is_file() and p!=receipt}
    require(actual.keys()==expected.keys(),"archive members differ from "+str(receipt))
    for key,path in actual.items():
        pin(path,expected[key])
    return len(actual)


def check_native(architecture,stamp,stats):
    native = ROOT/("runs/v2-"+architecture)
    rec = read(ROOT/("runs/v11-"+architecture+".json"))
    for name,field in (("parity.json","build"),("controller.exe","binary"),("lookup.bin","lookup")):
        pin(native/name,rec[field])
    pin(ROOT/"tools/native_sentinel.py",rec["checker"])
    pin(RUN/"ids.bin",rec["ids"])
    require(rec["receipt"]==stamp and rec["programs"]==24 and rec["assignments"]==11141120
            and rec["fresh_process_resumes"]==48 and rec["views"]==["canonical","R1"]
            and rec["pairs"]==stats["pairs"] and rec["ticks"]==stats["reference_ticks"]
            and rec["evaluation_steps"]==48*(stats["histories"]+stats["reference_ticks"])
            and len(rec["traces"])==21 and rec["compared_steps"]==48*sum(
                block["steps"] for block in rec["traces"].values()),"native totals "+architecture)
    return rec


def check_examples(stamp):
    root = ROOT/"examples/v11/replays"
    bundles = [x for x in root.iterdir() if x.is_dir()]
    for folder in bundles:
        rec = read(folder/"inspection.json")
        require(rec["mode"]=="locked" and rec["receipt"]==stamp and
                read(folder/"pair.json")["receipt"]==stamp,"wrong source "+str(folder))
        require({p.name for p in folder.iterdir()}==set(rec["sha256"])|{"inspection.json"},
                "unexpected example contents "+str(folder))
        for name,value in rec["sha256"].items():
            pin(folder/name,value)
    require(len(bundles)>0,"missing examples")
    return len(bundles)


def check_reports(stamp,examples):
    def report(name,tool,key="checker"):
        data = read(DOCS/(name+".json"))
        require(data["receipt"]==stamp,"wrong run in "+name)
        pin(ROOT/"tools"/(tool+".py"),data[key])
        return data
    audit = report("audit","audit_sentinel")
    pin(ROOT/"tools/sentinel_wiring.py",audit["questions"])
    require(audit["verified_deployments"]==11141120 and audit["physical_questions"]==44564480
            and audit["intervals"]==6120 and audit["comparisons"]==2040 and audit["families"]==42
            and audit["entries"]==len(read(RUN/"receipt.json")["sha256"]),"audit totals")
    old = report("continuity","sentinel_continuity")
    require(old["deployed"]==7143424 and old["purchased_questions"]==4*old["deployed"],
            "continuity totals")
    for tag,folder in (("v9","delta"),("v10","balance")):
        pin(ROOT/f"{folder}/replay.py",old["earlier"][tag]["source"])
    data = report("inputs","sentinel_inputs")
    require(data["history"]["sha256"]==read(RUN/"inputs.json")["distinct"]["sha256"]
            and data["audited_scenarios"]==524288,"input inventory")
    parts = report("parts","sentinel_parts")
    require(parts["pairs"]==524288 and parts["reconstructed_members"]==25165824,"parts totals")
    transfer = report("transfer","sentinel_transfer")
    pin(DOCS/"parts.json",transfer["parts"])
    pin(ROOT/"docs/v11-transfer-plan.md",transfer["plan"])
    pin(DOCS/"transfer.csv",transfer["table"])
    require(transfer["cases"]==524288 and transfer["settings_per_job"]==1024
            and transfer["draws"]==20000,"transfer totals")
    field = report("field","sentinel_field")
    pin(ROOT/"prepared_sentinel.py",field["reader"])
    pin(ROOT/"runs/v11-placements.bin.gz",field["placements"])
    require(field["installed_tables"]==589824 and field["plans"]==147456
            and field["hypothetical_tables"]==1572864,"field deployment totals")
    ceiling = report("ceiling","sentinel_limit")
    joint = report("joint","sentinel_joint")
    require(joint["seeds"]==16384 and joint["orientations"]==4
            and joint["placements"]==ceiling["placements"],"joint certificate inputs")
    bounds = report("frontier","sentinel_frontier")
    pin(DOCS/"ceiling.json",bounds["ceiling"])
    require(bounds["placements"]==ceiling["placements"],"wrong frontier inputs")
    pin(ROOT/"tools/sentinel_mounts.py",ceiling["generator"])
    pin(ROOT/"runs/v11-placements.bin.gz",ceiling["placements"])
    require(ceiling["orientations"]==4 and ceiling["menus"]==16384,"placement totals")
    extra = report("replication","sentinel_robustness","generator")
    pin(ROOT/"docs/v11-diagnostic-plan.md",extra["plan"])
    pin(DOCS/"replication.csv",extra["table"])
    require(extra["replicates"]==20000 and extra["comparisons"]==96,"replication totals")
    summary = report("report","report_sentinel","generator")
    for name,expected in summary["files"].items():
        pin(DOCS/name,expected)
    js = read(DOCS/"browser.json")
    require(js["receipts"]==stamp and js["deployments"]==audit["verified_deployments"]
            and js["imports"]==examples and js["comparisons"]==2040
            and js["replications"]==96 and js["practicePairs"]==512 and js["mixes"]==1020
            and js["parts"] and js["probes"]==11141120,"browser totals")
    return audit


def check_readers(development):
    plans = read(DOCS/"prepared.json")
    require(plans["development"]==development and plans["recorded_tables"]==9216,"wrong pilot")
    pin(ROOT/"examples/v11/prepared-pulse-27058.json",plans["example"])
    pin(ROOT/"prepared_sentinel.py",plans["reader"])
    pin(ROOT/"targeted_replay.py",plans["adapter"])
    old = read(DOCS/"legacy.json")
    pin(ROOT/"tests/fixtures/live-engine-v10.js",old["source"])
    pin(ROOT/"demo/live-engine.js",old["current"])
    pin(ROOT/"tools/sentinel_legacy.cjs",old["checker"])
    libraries = ("live-data","frontier-models","focus-models","pinpoint-models","horizon-models",
                 "prism-models","apex-models","delta-models","balance-models")
    for n,lib in enumerate(libraries,2):
        pin(ROOT/"demo"/(lib+".js"),old["editions"][str(n)]["library"])
    require(old["cases"]==55144 and old["generated"]==1416,"legacy coverage")


def index():
    freeze = read(ROOT/"configs/freeze-v11.json")
    for name,value in freeze["files"].items():
        pin(ROOT/name,value)
    pin(ROOT/"runs/v11-dev/receipt.json",freeze["development"])
    check_readers(freeze["development"])
    start = read(RUN/"start.json")
    require(start["files"]==freeze["files"] and start["mode"]=="locked"
            and start["config"]["seeds"]==list(range(401001,417385)),"different experiment")
    stamp = digest(RUN/"receipt.json")
    guard = summarize(RUN,"guarded",wanted_digest=stamp)
    local = summarize(RUN,"local",wanted_digest=stamp)
    require(guard["pairs"]==1081344 and guard["histories"]==2162688,"incomplete workload")
    examples = check_examples(stamp)
    audit = check_reports(stamp,examples)
    arm,x64 = (check_native(arch,stamp,guard) for arch in ("arm64","x64"))
    require(arm["target"]!=x64["target"] and arm["traces"]==x64["traces"],"native trace mismatch")
    paths = set()
    for pattern in ("docs/v11-*","docs/v11/*","examples/v11/**/*","tools/*sentinel*.py",
                    "tools/*sentinel*.cjs","tools/publish_local_v11.py","demo/sentinel*",
                    "demo/live*","demo/*.html","tests/test_sentinel*.py","runs/v11-*.json",
                    "configs/freeze-v11.json","READ-PLANS.md","READ-EVIDENCE.md","VERDICT-v11.md","requirements-v11.txt"):
        paths.update(p for p in ROOT.glob(pattern) if p.is_file() and p!=INDEX)
    require(ROOT/"VERDICT-v11.md" in paths,"missing verdict")
    return dict(format="counterpoint-v11-evidence",receipt=stamp,registered=len(freeze["files"]),
                members=audit["entries"],seeds=guard["seeds"],pairs=guard["pairs"],
                deployments=audit["verified_deployments"],examples=examples,
                steps_per_build=arm["compared_steps"],guarded=guard["checks"],local=local["checks"],
                sha256={p.relative_to(ROOT).as_posix():digest(p) for p in sorted(paths,key=lambda x:x.as_posix())})


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--full",action="store_true",help="rehash every member of both V11 archives")
    parser.add_argument("--record",action="store_true",help="create a new evidence index once, including --full")
    parser.add_argument("--sha256",help="pin the index to a known SHA-256")
    args = parser.parse_args()
    if args.sha256:
        require(not args.record,"cannot record with a pin")
        pin(INDEX,args.sha256)
    evidence = index()
    if args.record or args.full:
        for folder in (ROOT/"runs/v11-dev",RUN):
            print("Verified",check_archive(folder),"members in",folder.name,flush=True)
    if args.record:
        with INDEX.open("x",encoding="utf-8",newline="\n") as out:
            json.dump(evidence,out,indent=2)
            out.write("\n")
    require(read(INDEX)==evidence,"evidence index differs from the current files")
    print(f"Matched {len(evidence['sha256'])} evidence files and {evidence['registered']} registered files.")
    print("Index SHA-256",digest(INDEX))
    print("Campaign SHA-256",evidence["receipt"])
