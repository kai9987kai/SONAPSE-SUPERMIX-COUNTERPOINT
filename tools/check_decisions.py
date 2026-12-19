"""Check the offline Cold-panel simulation and each two- or four-answer path."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
METHODS = ("targeted","entropy")


def recorded(data):
    """Tie the starred simulated path back to the real paid transcript."""
    root = ROOT/"runs/v6"
    assert data["receipt"] == hashlib.sha256((root/"receipt.json").read_bytes()).hexdigest()
    run = json.loads((root/"start.json").read_bytes())
    assert data["seed"] == run["config"]["seeds"][0]
    with gzip.open(root/str(data["seed"])/"labels.json.gz") as stream:
        log = json.load(stream)["cold"]
    events = ["SET_A0","SET_A1","SET_B0","SET_B1","ARM","CANCEL","SWAP","FLIP_A",
              "IDLE","QUERY_A","QUERY_B","QUERY_XOR","RESET"]
    answers = ["WAIT","LEFT","RIGHT","UNKNOWN"]
    row = data["rows"][data["actual"]-1]
    assert row["bindings"] == [events[log["bindings"][i]] for i in (4,5,6,8)]
    for method in METHODS:
        arm = log["arms"][method]
        assert row[method]["remaining"] == arm["remaining"][:5]
        for i,(question,y) in enumerate(row[method]["questions"]):
            word,reply = arm["labels"][i]
            _,event,j = arm["order"][i]
            tokens = [events[t] for t in word]
            position = -4 if j == 2 else -2
            assert word[position]==event
            tokens[position] = "[" + tokens[position] + "]"
            assert question == " ".join(tokens) and y == answers[reply]


def check(page,demo):
    page.goto((demo/"decisions.html").as_uri())
    loc = page.locator
    assert loc("#simulation").is_visible(), loc("#issue").inner_text()
    data = page.evaluate("CP_DECISIONS")
    rows = data["rows"]
    assert len(rows)==24 and data["panel"]=="cold"
    assert len({tuple(r["bindings"]) for r in rows})==24
    assert loc("#receipt").inner_text()==data["receipt"]
    if demo==ROOT/"demo":
        recorded(data)
    assert loc("#assignments button").count()==24
    assert loc("#assignments [aria-pressed=true]").get_attribute("value")==str(data["actual"])
    assert loc(".page-link").first.get_attribute("href")=="horizon.html#cold"
    for b in (1,2):
        loc(f'.switch button[value="{b}"]').click()
        assert loc(".switch [aria-pressed=true]").get_attribute("value")==str(b)
        for m in METHODS:
            hits = [r[m]["inferred"][b-1]==r["id"] for r in rows]
            assert int(loc("#scores ."+m+" b").inner_text()) == sum(hits)
            assert loc("#assignments b."+m).all_text_contents()==["✓" if h else "×" for h in hits]
        # Keep browser round trips bounded while walking the complete grid.
        rendered = page.evaluate("""() => [...document.querySelectorAll('#assignments button')].map(tile => {
          tile.click();
          const values = selector => [...document.querySelectorAll(selector)].map(x=>x.textContent);
          const path = method => {
            const step = '#paths .'+method+' .step ';
            return [values(step+'code'), values(step+'b'), values(step+'.counts span')];
          };
          return [values('#bindings code'),path('targeted'),path('entropy')];
        })""")
        for r,(bindings,*paths) in zip(rows,rendered,strict=True):
            assert bindings[1::4] == r["bindings"]
            for i,m in enumerate(METHODS):
                p = r[m]
                assert bindings[2+i::4] == rows[p["inferred"][b-1]-1]["bindings"]
                words,replies,counts = paths[i]
                assert list(map(list,zip(words,replies,strict=True))) == p["questions"][:2*b]
                for j in range(1,2*b+1):
                    same = sum(x[m]["questions"][:j]==p["questions"][:j] for x in rows)
                    assert counts[2*j-2:2*j] == [f"{same} of 24 leading", f'{p["remaining"][j]} of 840 total']
        if loc("#next").is_enabled():
            loc("#next").click()
            assert loc("#assignments [aria-pressed=true] .miss").count()==1
        if loc("#actual").is_enabled():
            loc("#actual").click()
        assert loc("#assignments [aria-pressed=true]").get_attribute("value")==str(data["actual"])
        loc("#bindings button").first.click()
        key = rows[data["actual"]-1]["targeted"]["inferred"][b-1]
        assert loc("#assignments [aria-pressed=true]").get_attribute("value")==str(key)
    for width in (1280,800,740,390,320):
        page.set_viewport_size(dict(width=width,height=880))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),width
    print(f'Cold simulation verified for seed {data["seed"]}. Checked 24 assignments, both budgets and 96 method paths.')


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo",type=Path,default=ROOT/"demo")
    demo=parser.parse_args().demo.resolve()
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(offline=True,reduced_motion="reduce")
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("request",lambda r: errors.append(r.url) if not r.url.startswith("file:") else None)
        check(page,demo)
        browser.close()
    assert not errors,errors
