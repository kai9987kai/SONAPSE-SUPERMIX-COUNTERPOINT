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
    history = read(DOCS/"prepared-before-pooled.json")
    volatile = {"adapter","cold_prepare_ms","warm_prepare_ms","load_ms","five_lookups_us"}
    require(plans.keys()==history.keys() and all(plans[k]==history[k] for k in plans.keys()-volatile),
            "changed plans after adapter integration")
    old = read(DOCS/"legacy.json")
    pin(ROOT/"tests/fixtures/live-engine-v10.js",old["source"])
    pin(ROOT/"demo/live-engine.js",old["current"])
    pin(ROOT/"tools/sentinel_legacy.cjs",old["checker"])
    libraries = ("live-data","frontier-models","focus-models","pinpoint-models","horizon-models",
                 "prism-models","apex-models","delta-models","balance-models")
    for n,lib in enumerate(libraries,2):
        pin(ROOT/"demo"/(lib+".js"),old["editions"][str(n)]["library"])
    require(old["cases"]==55144 and old["generated"]==1416,"legacy coverage")


def check_matched_exports(run,stamp):
    from tools.pooled_case import extract,persist
    cases = ((801005,"pulse",2,"targeted","guarded","parcel",129),
             (866536,"blackout",1,"pooled","local","phantom",32768))
    for args in cases:
        folder = ROOT/"examples/v11/paired"/f"{args[-2]}-{args[-1]}"
        persist(extract(run,*args,pin=stamp),folder,verify=True)
    return len(cases)


def rate_inventory(rows,panels):
    """Each summary row reports two checks. A null exclusion is still a result."""
    expected = {(panel,peer,mode) for panel in ("pulse","blackout")
                for peer in ("guarded","both") for mode in ("known","shared")}
    observed = {}
    for panel,peer,known,shared,_ in rows:
        for mode,end in (("known",known),("shared",shared)):
            key = panel,peer,mode
            require(key in expected and key not in observed,"unexpected or duplicate rate check")
            require(panels[panel][peer][mode]["through"]==end,"different rate check")
            observed[key] = end
    require(observed.keys()==expected,"missing protected inspection-rate checks")
    return len(observed)


def check_followup():
    """Check the independent follow-up and keep its receipt and decisions distinct."""
    from tools.pooled_summary import summarize as paired_summary
    run = ROOT/"runs/pooled"
    reports = ROOT/"docs/pooled"
    stamp = digest(run/"receipt.json")
    freeze = read(ROOT/"configs/freeze-pooled.json")
    pin(ROOT/"runs/pooled-dev/receipt.json",freeze["pilot"])
    for key,value in freeze["files"].items():
        pin(ROOT/key,value)
    header = read(run/"start.json")
    require(header["mode"]=="locked" and header["time"]>=freeze["time"] and
            header["files"]==freeze["files"] and
            header["config"]==read(ROOT/"configs/pooled.json")["locked"],"wrong follow-up registration")
    count = len(read(run/"receipt.json")["sha256"])
    paired = paired_summary(run,stamp,with_overlap=True)
    require(paired["seeds"]==65536 and paired["pairs"]==262144 and paired["variants"]==524288
            and paired["comparisons"]==256 and len(paired["overlap"])==20,"follow-up coverage")
    def report(name,tool="audit_pooled",field="checker"):
        doc = read(reports/(name+".json"))
        require(doc["receipt"]==stamp,"wrong follow-up in "+name)
        pin(ROOT/("tools/"+tool+".py"),doc[field])
        if "extra" in doc:
            source = {"buyers":"sentinel_wiring","jobs":"pooled_statistics","intervals":"pooled_statistics"}
            pin(ROOT/("tools/"+source.get(name,"native_sentinel")+".py"),doc["extra"])
        return doc
    buyers = report("buyers")
    adapter = read(reports/"adapter.json")
    pin(ROOT/"targeted_replay.py",adapter["adapter"])
    pin(ROOT/"tools/pooled_adapter.py",adapter["checker"])
    for name,lock,blocks in (("pilot",freeze["pilot"],2),("followup",stamp,256)):
        sample = adapter[name]
        require(sample["receipt"]==lock and sample["blocks"]==blocks and sample["devices"]==512 and
                sample["panels"]==1024 and sample["assignments"]==14336 and
                sample["questions"]==28672 and sample["standalone_first_arms"]==1024 and
                sample["standalone_questions"]==2048,"incomplete connected check on "+name)
    jobs = report("jobs")
    test = report("intervals")
    effects = report("effects","pooled_report","tool")
    stability = report("stability","pooled_stability")
    pin(ROOT/"docs/pooled-stability-plan.md",stability["plan"])
    pin(ROOT/"tools/pooled_statistics.py",stability["analysis"])
    require(stability["draws"]==20000 and len(stability["groups"])==12 and
            len(stability["conditions"])==64 and
            all(sum(r["histogram"])==20000 and r["histogram"][-1]==r["all_five"]
                for r in stability["groups"]),"sensitivity analysis coverage")
    require(buyers["answers"]==3670016 and buyers["deployments"]==1835008 and
            buyers["exact_protection_checks"]==1048576 and
            buyers["ticks"]==read(run/"training.json")["ticks"],"buyer checks")
    require(jobs["history"]==read(run/"jobs.json")["history"] and
            jobs["matched"]==262144 and jobs["scored"]==524288 and
            jobs["history"]["fresh_distinct"]==1441792,"paired history coverage")
    require(test["replicates"]==effects["draws"]==20000 and
            test["comparisons"]==effects["comparisons"]==256 and len(effects["effects"])==80
            and test["decisions"]==effects["decisions"]==paired["checks"],"paired intervals")
    pin(ROOT/"docs/pooled-diagnostics.md",effects["plan"])
    pin(ROOT/"tools/pooled_statistics.py",effects["analysis"])
    pin(ROOT/"demo/paired-data.js",effects["viewer"])
    for name,value in effects["files"].items():
        pin(reports/name,value)
    bounds = report("bounds","pooled_opportunity")
    require(bounds["seeds"]==65536 and bounds["orientations"]==4 and
            set(bounds["panels"])=={"pulse","blackout"},"conditional checks")
    for name,pin_value in bounds["dependencies"].items():
        pin(ROOT/("tools/"+name+".py"),pin_value)
    for record in bounds["panels"].values():
        require(set(record["budgets"])=={"1","2"} and len(record["shared_workload_plan"])==3 and
                all(len(row["tests"])==15 for group in record["simultaneous"].values()
                    for row in group.values()),"incomplete bound calculation")
    from tools.pooled_certificates import audit as verify_upper_bounds
    require(read(reports/"certificates.json")==verify_upper_bounds(),"conditional certificates differ")
    from tools.pooled_sensitivity import audit as verify_sensitivity
    sensitivity = read(reports/"sensitivity.json")
    require(sensitivity==verify_sensitivity(),"installation sensitivity changed")
    restored = read(reports/"reorientation.json")
    pin(reports/"sensitivity.json",restored["source"])
    pin(ROOT/"tools/pooled_reorientation.py",restored["checker"])
    for name in ("main","paired"):
        require(len(restored[name])==len(sensitivity[name]["comparisons"])==32,"sensitivity coverage")
        for col,r in zip(restored[name],sensitivity[name]["comparisons"],strict=True):
            require(col["key"]==[r[k] for k in ("suite","panel","budget","buyer","peer")],
                    "boundary comparison")
            expected = {**r["minimum_changes"],"mean":r["nonpositive_mean"]}
            require(set(col["boundary"])==set(expected),"sensitivity components")
            for key,n in expected.items():
                if n:
                    limit = {"share":-1,"coverage":(sensitivity[name]["seeds"]-1)//10,
                             "loss_upper":-sensitivity[name]["loss_limit"]-1}.get(key,0)
                    before,after = col["boundary"][key]
                    require(before>limit>=after,"installation boundary")
                else:
                    require(col["boundary"][key] is None,"unexpected installation change")
    field = report("field","pooled_field")
    pin(ROOT/"prepared_pooled.py",field["reader"])
    pin(ROOT/"tools/audit_pooled.py",field["audit"])
    require(field["installed_tables"]==262144 and field["plans"]==131072 and
            field["all_placement_tables"]==1048576,"prepared Pooled tables")
    js = read(reports/"browser.json")
    pin(ROOT/"tools/paired_browser_check.cjs",js["checker"])
    pin(ROOT/"demo/paired.js",js["reader"])
    require(js["data"]==effects["viewer"] and js["receipt"]==stamp and js["views"]==80
            and js["seed_comparisons"]==5242880 and js["deployments"]==buyers["deployments"]
            and js["seed_csv_rows"]==131072 and js["mixtures"]==8080,"paired browser coverage")
    require(js["format"]=="counterpoint.paired.browser.v2" and js["device_gaps"]==10485760 and
            js["profile_rows"]==65536 and len(js["joint"])==10,"device profile coverage")
    for record in paired["overlap"]:
        counts = js["joint"][record["buyer"]+"-"+record["peer"]][int(record["workload"]=="inspected")]
        fields = ("all_tied","win_only","loss_only","mixed","won_every","lost_every")
        require([record["all_eight"][key] for key in fields]==counts,"device profile mismatch")
    from tools.pooled_mixture import browser as rates_data,report as rates_summary
    mixes = read(reports/"mixtures.json")
    require(mixes==rates_summary(run,ROOT/"runs/pooled-mixture.bin.gz") and
            len(mixes["conditions"])==80 and len(mixes["groups"])==15,"rate bands differ")
    rates = read(reports/"rates.json")
    pin(ROOT/"tools/paired_rates_check.cjs",rates["checker"])
    pin(ROOT/"demo/paired-rateview.js",rates["reader"])
    pin(ROOT/"demo/paired-rates.js",rates["data"])
    pin(reports/"mixtures.json",rates["proof"])
    require((ROOT/"demo/paired-rates.js").read_bytes()==rates_data(mixes) and
            rates["axes"]==160 and rates["conditions"]==8080 and rates["receipt"]==stamp and
            rates["devices"]==8080*65536 and rates["csv_rows"]==1515 and rates["detail_rows"]==8080 and
            rates["draws"]==20000 and rates["covered"]==mixes["covered"]>=19000,"rate viewer mismatch")
    from tools.pooled_rate_bound import verify as verify_limits
    limits = read(reports/"rate-bound.json")
    pin(ROOT/"tools/pooled_rate_search.py",limits["solver"])
    rate_checks = rate_inventory(verify_limits(limits),limits["panels"])
    playback = read(reports/"traces.json")
    pin(ROOT/"tools/paired_traces_check.cjs",playback["checker"])
    pin(ROOT/"demo/paired-replay.js",playback["reader"])
    pin(ROOT/"demo/live-engine.js",playback["engine"])
    pin(ROOT/"demo/paired-examples.js",playback["data"])
    pin(ROOT/"tools/pooled_examples.py",playback["export"])
    require(playback["receipt"]==stamp and playback["study"]==effects["viewer"] and
            playback["questions"]==buyers["answers"] and
            playback["deployments"]==buyers["deployments"] and playback["matrices"]==8*24*24 and
            playback["projected"]==24*24*jobs["matched"] and playback["examples"]>0 and
            playback["replayed"]==playback["examples"]*96 and
            playback["matrices"]<=playback["filled"]<=9*playback["matrices"],"paired replay coverage")
    stream = read(reports/"live.json")
    pin(ROOT/"tools/paired_live_check.cjs",stream["checker"])
    pin(ROOT/"demo/paired-live.js",stream["library"])
    pin(ROOT/"demo/live.js",stream["lab"])
    require(stream["receipt"]==stamp and stream["deployments"]==buyers["deployments"] and
            stream["aliases"]==65536*2*5*2*3 and stream["transfers"]==160 and
            stream["ticks"]==62994 and stream["practice"]==560 and stream["engine"]==playback["engine"] and
            stream["reader"]==playback["reader"] and stream["ids"]==js["data"] and
            stream["examples"]==playback["data"],"matched Live transfers")
    builds = []
    steps = 48*sum(x["ticks"]+2*x["pairs"] for x in read(run/"jobs.json")["blocks"].values())
    for arch in ("arm64","x64"):
        proof = report(arch)
        parent = ROOT/("runs/v2-"+arch)
        for name,key in (("parity.json","build"),("controller.exe","binary"),("lookup.bin","lookup")):
            pin(parent/name,proof[key])
        require(proof["programs"]==24 and proof["pairs"]==524288 and
                proof["assignments"]==buyers["deployments"] and proof["views"]==["canonical","R1"]
                and proof["fresh_process_resumes"]==96 and proof["compared_steps"]==steps and
                len(proof["traces"])==16,"paired C99 totals")
        builds.append(proof)
    require(builds[0]["target"]!=builds[1]["target"] and builds[0]["traces"]==builds[1]["traces"],
            "paired native architectures disagree")
    return dict(receipt=stamp,registered=len(freeze["files"]),members=count,seeds=paired["seeds"],
                pairs=paired["pairs"],variants=paired["variants"],checks=paired["checks"],
                exports=check_matched_exports(run,stamp),rate_checks=rate_checks,
                deployments=buyers["deployments"],steps_per_build=steps,overlap=paired["overlap"])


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
    paired = check_followup()
    paths = set()
    for pattern in ("docs/pooled*","docs/pooled/*","tools/*pooled*.py",
                    "tools/paired_browser_check.cjs","tools/paired_traces_check.cjs","tools/paired_rates_check.cjs",
                    "tools/paired_live_check.cjs","tools/paired_case_check.cjs",
                    "tests/test_pooled*.py","prepared_pooled.py","targeted_replay.py","runs/pooled-mixture.bin.gz",
                    "configs/freeze-pooled.json","configs/pooled*.json","PROTOCOL-pooled.md",
                    "demo/paired*","REPRODUCE.md","README.md","docs/v11-*","docs/v11/*","examples/v11/**/*","tools/*sentinel*.py",
                    "tools/*sentinel*.cjs","tools/publish_local_v11.py","demo/sentinel*",
                    "demo/live*","demo/*.html","tests/test_sentinel*.py","runs/v11-*.json",
                    "runs/v11-placements.bin.gz","runs/pooled-placements.bin.gz",
                    "configs/freeze-v11.json","READ-PLANS.md","READ-EVIDENCE.md","VERDICT-v11.md","requirements-v11.txt"):
        paths.update(p for p in ROOT.glob(pattern) if p.is_file() and p!=INDEX)
    require(ROOT/"VERDICT-v11.md" in paths,"missing verdict")
    return dict(format="counterpoint-v11-evidence",receipt=stamp,registered=len(freeze["files"]),
                members=audit["entries"],seeds=guard["seeds"],pairs=guard["pairs"],paired=paired,
                deployments=audit["verified_deployments"],examples=examples,
                steps_per_build=arm["compared_steps"],guarded=guard["checks"],local=local["checks"],
                sha256={p.relative_to(ROOT).as_posix():digest(p) for p in sorted(paths,key=lambda x:x.as_posix())})


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--full",action="store_true",help="rehash every member of the four study archives")
    parser.add_argument("--record",action="store_true",help="create a new evidence index once, including --full")
    parser.add_argument("--sha256",help="pin the index to a known SHA-256")
    args = parser.parse_args()
    if args.sha256:
        require(not args.record,"cannot record with a pin")
        pin(INDEX,args.sha256)
    evidence = index()
    if args.record or args.full:
        for folder in (ROOT/"runs/v11-dev",RUN,ROOT/"runs/pooled-dev",ROOT/"runs/pooled"):
            print("Verified",check_archive(folder),"members in",folder.name,flush=True)
    if args.record:
        with INDEX.open("x",encoding="utf-8",newline="\n") as out:
            json.dump(evidence,out,indent=2)
            out.write("\n")
    require(read(INDEX)==evidence,"evidence index differs from the current files")
    print(f"Matched {len(evidence['sha256'])} evidence files and {evidence['registered']} registered files.")
    print("Index SHA-256",digest(INDEX))
    print("Campaign SHA-256",evidence["receipt"])
