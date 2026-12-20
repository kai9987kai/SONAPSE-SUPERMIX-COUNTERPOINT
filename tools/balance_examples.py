"""Rebuild the ten V10 examples in one pass over the sealed archive.

Examples explain wins and limitations. They were selected after evaluation
and never enter a score, controller or decision.
"""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from challenge.domain import trace
from counterpoint.export import decode
from counterpoint.io import ROOT, read, unpack
from tools.balance_export import Cases, write_files

# A directory name, panel, seed, replay budget, control, family, and which
# policy solved the first one-sided pair (win means Targeted).
CASES = (
    ("pulse-1-win","pulse",90007,1,"local","primary","win"),
    ("pulse-1-loss","pulse",90054,1,"local","primary","loss"),
    ("pulse-2-win","pulse",90007,2,"local","primary","win"),
    ("blackout-1-win","blackout",90007,1,"local","primary","win"),
    ("blackout-2-win","blackout",90007,2,"local","primary","win"),
    ("duplex-1-loss","duplex",90105,1,"local","primary","loss"),
    ("rotary-1-win","rotary",90007,1,"local","primary","win"),
    ("stress-2-loss","stress",90003,2,"local","primary","loss"),
    ("pulse-2-guarded","pulse",90035,2,"guarded","primary","loss"),
    ("pulse-2-transfer","pulse",90035,2,"local","transfer","loss"),
)


def inspect(payload,direction):
    peer = payload["peer"]
    errors = {}
    for name,raw in payload["tables"].items():
        rows = decode(bytes(raw))
        failures = []
        for word in payload["words"]:
            state = 0
            for tick,(event,y) in enumerate(zip(word,trace(word),strict=True)):
                state,actual = rows[state][event]
                if actual!=y:
                    failures.append(tick)
                    break
        errors[name] = min(failures,default=None)
    winner,loser = ("targeted",peer) if direction=="win" else (peer,"targeted")
    if errors["reference"] is not None or errors[winner] is not None or errors[loser]!=payload["tick"]:
        raise ValueError("case does not demonstrate the claimed difference")


def rebuild(run,out):
    if out.resolve().is_relative_to(run.resolve()) or (out.exists() and any(out.iterdir())):
        raise ValueError("choose an empty folder outside the archive")
    cases = Cases(run)
    cases.load(i for _,p,s,b,a,_,_ in CASES for i in cases.ids(p,s,b,a))
    for name,panel,seed,budget,peer,cell,direction in CASES:
        ids = cases.ids(panel,seed,budget,peer)
        index = cases.reversal(ids,direction,cell)
        if index is None:
            raise ValueError("missing example "+name)
        payload = cases.pair(panel,seed,budget,peer,index)
        inspect(payload,direction)
        log = unpack(run/str(seed)/"labels.json.gz")[panel]
        write_files(out/name,payload,log)
        print(name,cases.groups[index]["cell"],"pair",index+1,"tick",payload["tick"]+1)


def verify(run,folder):
    with TemporaryDirectory() as tmp:
        parent = Path(tmp)
        rebuild(run,parent)
        for f in parent.glob("*/*"):
            if (folder/f.relative_to(parent)).read_bytes()!=f.read_bytes():
                raise ValueError("example mismatch in "+str(f.relative_to(parent)))
    print("Verified all histories, controller bytes and paid transcripts.")


def verify_live(folder):
    """Load and re-export each example offline. Compare every browser step."""
    import json
    from playwright.sync_api import sync_playwright
    from tools.check_live import check_trace, download
    problems = []
    rows = 0
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch()
        last = None
        for name,panel,seed,budget,peer,_,direction in sorted(CASES,key=lambda spec:spec[1]):
            if last!=panel:
                if last is not None:
                    page.close()
                last = panel
                page = browser.new_page(offline=True,reduced_motion="reduce")
                page.set_default_timeout(60000)
                page.on("pageerror",lambda e:problems.append(str(e)))
                page.on("request",lambda r:problems.append(r.url) if not r.url.startswith("file:") else None)
                page.goto((ROOT/"demo/live.html").as_uri()+f"#v10={seed},{budget},{peer},{panel}")
                loc = page.locator
                loc("#lab").wait_for()
            path = folder/name/"pair.json"
            packet = read(path)
            inspect(packet,direction)
            loc("#file").set_input_files(path.resolve())
            page.get_by_text("Imported test",exact=True).wait_for()
            if json.loads(download(page,"#save",Path(tmp)))!=packet:
                raise ValueError("imported programs or first-error cursor changed")
            end = len(packet["words"][0])-1
            if packet["tick"]<end:
                loc("#stop").set_checked(False)
                loc("#finish").click()
            if not loc("#finish").is_disabled():
                raise ValueError("expected a completed imported pair")
            packet["tick"] = end
            check_trace(packet,download(page,"#trace",Path(tmp)))
            rows += 6*(packet["tick"]+1)
            if not loc("#sample").inner_text().startswith("0 complete"):
                raise ValueError("archive changed the continuous stream")
            loc("#return").click()
            print("Checked",name,flush=True)
        browser.close()
    if problems:
        raise ValueError(problems)
    print("Verified",rows,"browser trace rows including resets and both members.")


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--run",type=Path,default=Path("runs/v10"))
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out",type=Path)
    mode.add_argument("--verify",type=Path)
    mode.add_argument("--live",type=Path,help="run the examples through the offline Live importer")
    args = cli.parse_args()
    if args.live:
        verify_live(args.live)
    elif args.verify:
        verify(args.run,args.verify)
    else:
        rebuild(args.run,args.out)
