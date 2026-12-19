"""Check offline V7 panels, exactness, seed transitions, CSV and Live lab."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FAMILIES = ("handoff", "orbit", "occlusion", "residue")


def download(page, selector):
    with page.expect_download() as result:
        page.locator(selector).click()
    return result.value.path()


def outcome(delta):
    return "win" if delta > 0 else "loss" if delta < 0 else "tie"


def close(node, rate):
    assert abs(float(node.inner_text().rstrip(" pp%")) - rate * 100) <= .00501


def read(path):
    return json.loads(path.read_bytes())


def references(demo):
    run = ROOT / "runs/v7"
    if demo == ROOT / "demo" and (run / "receipt.json").exists():
        source = {name: read(run / (name + ".json")) for name in ("ids", "contrast", "decision", "selection")}
        source["panels"] = read(run / "start.json")["config"]["panels"]
        source["receipt"] = hashlib.sha256((run / "receipt.json").read_bytes()).hexdigest()
        source["exact"] = [r["witness"] == [] for r in read(run / "products.json")]
        with gzip.open(run / "scores.json.gz") as file:
            source["scores"] = json.load(file)
        return source


def check_panel(page, panel, source):
    loc = page.locator
    loc(f'#panels button[value="{panel}"]').click()
    page.wait_for_function("p => document.querySelector('#panels button[aria-pressed=true]').value === p", arg=panel)
    meta = json.loads(page.evaluate("""p => {
        const {scores,exact,models,probes,remaining,...meta} = CP_PRISM.panels[p];
        return JSON.stringify(meta);
    }""",panel))
    arms, seeds, budgets = meta["arms"], meta["seeds"], meta["budgets"]
    assert loc("#hash").inner_text() == meta["receipt"]
    assert loc("#peer").input_value() == "peak"
    assert loc("#peer option").count() == len(arms)-1
    assert loc("#budgets button").count() == len(budgets)
    assert loc("#methods .method").count() == len(arms)
    if source:
        assert meta["receipt"] == source["receipt"]
        assert meta["common"] == source["panels"][panel]["common"]
        assert arms == source["panels"][panel]["arms"]
        assert meta["selection"] == source["selection"][panel]["winner"]
        for key in ("contrast", "decision"):
            assert meta[key] == source[key][panel]
        models, scores, exact = source["ids"][panel], source["scores"], source["exact"]
    else:
        models, scores, exact = json.loads(page.evaluate("""p => {
            const d=CP_PRISM.panels[p]; return JSON.stringify([d.models,d.scores,d.exact]);
        }""", panel))

    def model(s,b,a):
        return models[str(s)][str(b)][a]

    def count(s,b,a):
        table = scores[model(s,b,a)]
        return sum(table[c]["complete"] for c in FAMILIES)

    denominator = sum(scores[model(seeds[0],1,"targeted")][c]["groups"] for c in FAMILIES)
    fixed = loc("#fixed").inner_text()
    for i,key in enumerate(("consistent", "strict", "promotion")):
        assert ("passed" in loc("#flags strong").nth(i).inner_text()) == meta["decision"][key]
    changes = {}
    for i,b in enumerate(budgets):
        changes[b] = [count(s,b,"targeted") - count(s,b,"peak") for s in seeds]
        gain = sum(changes[b]) / (len(seeds)*denominator)
        close(loc("#budgets strong").nth(i),gain)
        if b not in (1,2):
            continue
        card = loc("#snapshots article").nth(i)
        assert card.locator(".total").inner_text() == f'{meta["common"] + 2*b} paid labels'
        close(card.locator(".rates strong").last,gain)
        wtl = Counter(map(outcome, changes[b]))
        assert [int(v.split()[0]) for v in card.locator(".outcome button").all_text_contents()] == [
            wtl[k] for k in ("win","tie","loss")]
        for j,arm in enumerate(("targeted","peak")):
            n = sum(exact[model(s,b,arm)] for s in seeds)
            assert card.locator(".rates small").nth(j).inner_text() == f"{n}/{len(seeds)} exact"
            close(card.locator(".rates strong").nth(j),sum(count(s,b,arm) for s in seeds)/(len(seeds)*denominator))
        categories = []
        for seed in seeds:
            t,p = model(seed,b,"targeted"),model(seed,b,"peak")
            categories.append("same" if t==p else "exact" if exact[t] else "inexact")
        for key in ("same","exact","inexact"):
            button = loc(f'#auditRows button[value="audit-{key}"]').nth(i)
            assert int(button.inner_text()) == categories.count(key)
            assert button.is_enabled() == (key in categories)
        result = meta["contrast"][str(b)]["peak"]
        close(loc(f'#panels button[value="{panel}"] code').nth(i), result["gain"])
        assert [int(v.split()[-1].replace(",","")) for v in card.locator(".trials strong").all_text_contents()] == [
            result["only_targeted"],result["only_baseline"]]
        for c in FAMILIES:
            close(loc(f'#familyGrid button[value="{c}"] code').nth(i),result["by_cell"][c])
    loc("#auditRows button:enabled").last.click()
    assert loc("#filter").input_value().startswith("audit-")
    assert loc("#seedList button").count() == int(loc("#auditRows button:enabled").last.inner_text())
    loc("#reset").click()
    paths = page.evaluate("""p => {
        const {seeds,probes}=CP_PRISM.panels[p];
        return seeds.map(s => ["targeted","peak"].map(a =>
          probes[s][a].slice(0,4).map(k => CP_PRISM.vocabulary[k][0])));
    }""",panel)
    for budget in (1,2):
        loc("#traceBudget").select_option(str(budget))
        first = [next((i+1 for i in range(2*budget) if x[i]!=y[i]),0) for x,y in paths]
        for i in range(2*budget+1):
            row = loc(f'#firstChange button[value="diff{i}"]')
            assert int(row.locator("code").first.inner_text()) == first.count(i)
            if i in first:
                gain = sum(d for d,k in zip(changes[budget],first) if k==i) / (first.count(i)*denominator)
                close(row.locator("code").last,gain)
        loc("#firstChange button:enabled").first.click()
        value = int(loc("#filter").input_value()[4:])
        assert loc("#seedList button").count() == first.count(value)
        assert loc("#budgets button").nth(budget-1).get_attribute("aria-pressed") == "true"
        loc("#peer").select_option("random")
        assert loc("#filter").input_value() == "all"
        loc("#reset").click()
    transitions = [outcome(a)+"-"+outcome(b) for a,b in zip(changes[1],changes[2])]
    assert loc("#matrix button").count() == 9
    for option,n in Counter(transitions).items():
        btn = loc(f'#matrix button[value="{option}"]')
        assert int(btn.inner_text()) == n
        btn.click()
        assert loc("#seedList button").count() == n
    with download(page,"#exportSeeds").open(encoding="utf-8",newline="") as file:
        subset = list(csv.DictReader(file))
    assert {int(row["seed"]) for row in subset} == {s for s,k in zip(seeds,transitions) if k == option}
    assert all(row["first"] + "-" + row["second"] == option and row["panel"] == panel for row in subset)
    loc("#reset").click()
    loc("#metric").select_option("exact")
    bits = [(exact[model(s,1,"targeted")],exact[model(s,1,"peak")]) for s in seeds]
    assert loc("#task").is_disabled()
    assert [int(v) for v in loc("#exactRows code").all_text_contents()] == [
        bits.count(pair) for pair in ((True,True),(True,False),(False,True),(False,False))]
    loc("#exactRows button:enabled").first.click()
    assert loc("#seedList button").count() == int(loc("#exactRows button[aria-pressed=true] code").inner_text())
    loc('#familyGrid button[value="orbit"]').click()
    assert loc("#task").input_value() == "orbit"
    assert loc("#peer").input_value() == "peak"
    loc("#metric").select_option("successes")
    loc("#task").select_option("orbit")
    loc("#seed").select_option(str(seeds[-1]))
    assert [int(v) for v in loc("#detail .focus code").all_text_contents()[:2]] == [
        scores[model(seeds[-1],1,a)]["orbit"]["successes"] for a in ("targeted","peak")]
    loc('button.method[data-method="random"]').click()
    assert loc("#peer").input_value() == "random"
    assert loc("#fixed").inner_text() == fixed
    loc("#budgets button").nth(1).click()
    assert loc("#trajectory").is_visible()
    leader_rows = loc("#leaders button")
    assert leader_rows.count() == 9
    assert loc("#leaders .trueFit.possible").count() == 9
    assert loc("#leaders .selectedFit").count() == 9
    sizes = list(map(int,loc("#leaders code").all_text_contents()))
    assert sizes[0] <= 24 and min(sizes)>0
    for path in (sizes[:5],sizes[:1]+sizes[5:]):
        assert path == sorted(path,reverse=True)
    leader_rows.first.click()
    assert "Start" in loc("#leaderNote").inner_text()
    leader_rows.nth(4).click()
    assert "Targeted Q4" in loc("#leaderNote").inner_text()
    before = page.evaluate("([p,s]) => CP_PRISM.panels[p].remaining[s]", [panel,seeds[-1]])
    assert [int(v) for v in loc("#counts code").all_text_contents()] == before["targeted"][:5]+before["random"][:5]
    loc("#seeQuestions").click()
    assert loc("#ledger").evaluate("el => el.open")
    loc("#budgets button").last.click()
    assert loc("#ledger").is_visible()
    loc("#questions .question").first.wait_for()
    probes = page.evaluate("""([p,s]) => Object.fromEntries(
        Object.entries(CP_PRISM.panels[p].probes[s]).map(([a,ids]) => [a,ids.map(i => CP_PRISM.vocabulary[i])])
    )""",[panel,seeds[-1]])
    with download(page,"#exportProbes").open(encoding="utf-8",newline="") as file:
        questions = list(csv.DictReader(file))
    menu = page.evaluate("""([p,s]) => Object.fromEntries(
        Object.entries(CP_PRISM.panels[p].choices[s]).map(([a,k]) => [a,CP_PRISM.menus[k]])
    )""",[panel,seeds[-1]])
    assert [int(v) for v in loc("#windows div:not(:first-child) span").all_text_contents()] == (
        menu["targeted"][:4] + menu["random"][:4])
    assert len(questions) == 2*budgets[-1]
    for i,r in enumerate(questions):
        assert int(r["targeted_eligible"]) == menu["targeted"][i]
        assert int(r["peer_eligible"]) == menu["random"][i]
        assert int(r["label"]) == meta["common"] + i + 1
        assert [r["targeted_input"],r["targeted_answer"]] == probes["targeted"][i]
        assert [r["peer_input"],r["peer_answer"]] == probes["random"][i]
        for field in ("peer_input","targeted_input"):
            assert r[field].count("[") == r[field].count("]") == 1
    if source:
        with gzip.open(ROOT/"runs/v7"/str(seeds[-1])/"labels.json.gz") as file:
            log = json.load(file)[panel]
        assert len(log["common"]) == meta["common"]
        for arm,prefix in (("targeted","targeted"),("random","peer")):
            path = log["arms"][arm].get("remaining")
            if path:
                assert [int(q[prefix+"_before"]) for q in questions] == path[:-1]
                assert [int(q[prefix+"_after"]) for q in questions] == path[1:]
    count_rows = 0
    # Check the exact CSV bytes in bounded chunks, including all panel rows.
    with download(page,"#export").open("rb") as file:
        assert file.readline().rstrip() == b"panel,seed,replays,labels,method,table_id,cell,groups,complete,successes,exact"
        values = {}
        for s in seeds:
            rows = []
            for b in budgets:
                for a in arms:
                    key = model(s,b,a)
                    if key not in values:
                        suffixes = []
                        for c in meta["cells"]:
                            q = scores[key][c]
                            suffixes.append(f'{key},{c},{q["groups"]},{q["complete"]},{q["successes"]},{int(exact[key])}\r\n')
                        values[key] = suffixes
                    prefix = f'{panel},{s},{b},{meta["common"]+2*b},{a},'
                    rows.extend(prefix+suffix for suffix in values[key])
            raw = "".join(rows).encode("utf-8")
            assert file.read(len(raw)) == raw
            count_rows += len(rows)
        assert not file.read(1)
    loc("#reset").click()
    loc("#seedList button").first.click()
    loc("#seedList [aria-pressed=true]").press("ArrowDown")
    assert loc("#seedList button").nth(1).get_attribute("aria-pressed") == "true"
    for width in (980,760,390,320):
        page.set_viewport_size({"width":width,"height":860})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    page.set_viewport_size({"width":1280,"height":860})
    archive = []
    loc("#filter").select_option("inexact")
    assert loc("#seedList button").count() == sum(not exact[model(s,1,"targeted")] for s in seeds)
    loc("#reset").click()
    both = [s for s,values in meta.get("examples",{}).items()
            if {"win","loss"}.issubset(values.get("1",{}))]
    assert loc("#mixedSeeds").is_visible() == bool(both)
    if both:
        loc("#mixedSeeds").click()
        assert loc("#seedList button").count() == len(both)
        assert loc("#seed").input_value() == both[0]
        for kind,cls in (("win","pos"),("loss","neg")):
            item = meta["examples"][both[0]]["1"][kind]
            link = loc("#archived a."+cls)
            assert "Tick " + str(item["tick"]+1) in link.inner_text()
            archive.append((panel,link.evaluate("a=>a.href"),item))
        loc("#reset").click()
    example = next(((s,b,kind,row) for s,values in meta.get("examples",{}).items()
                    for b,saved in values.items() for kind,row in saved.items()),None)
    if example:
        s,b,kind,row = example
        assert row["cell"] in FAMILIES
        loc("#budgets button").nth(budgets.index(int(b))).click()
        loc("#seed").select_option(s)
        link = loc("#archived a." + ("pos" if kind == "win" else "neg"))
        href = f"live.html?archive={row['key']}#v7={s},{b},peak,{panel}"
        assert link.get_attribute("href") == href
        if not both:
            archive.append((panel,link.evaluate("a=>a.href"),row))
        loc("#metric").select_option("successes")
        assert loc("#archive").is_hidden()
        loc("#reset").click()
    return count_rows, archive


def check_live(page,examples,panels,seeds):
    loc = page.locator
    loc("#seed").select_option(str(seeds[-1]))
    loc("#peer").select_option("peak")
    loc("#budgets button").nth(1).click()
    assert loc("#launch").get_attribute("href") == f"live.html#v7={seeds[-1]},2,peak,{panels[-1]}"
    receipt = loc("#hash").inner_text()
    loc("#launch").click()
    loc("#lab").wait_for(state="visible")

    def load(record):
        loc("#file").set_input_files({"name":"sample.json","mimeType":"application/json",
                                      "buffer":json.dumps(record).encode()})

    for panel in (panels[-1],panels[0]):
        page.get_by_text("V7 · " + panel.capitalize().replace("_"," "),exact=True).wait_for()
        assert loc("#report").get_attribute("href") == "prism.html#" + panel
        assert [loc("#"+key).input_value() for key in ("seed","budget","peer")] == [str(seeds[-1]),"2","peak"]
        loc("#finish").click()
        payload = json.loads(download(page,"#save").read_bytes())
        assert payload["format"] == "counterpoint.live.v7" and payload["receipt"] == receipt
        assert payload["panel"] == panel
        with download(page,"#trace").open(encoding="utf-8",newline="") as file:
            assert {row["panel"] for row in csv.DictReader(file)} == {panel}
        load(payload)
        page.get_by_text("Imported test",exact=True).wait_for()
        changed = json.loads(json.dumps(payload))
        changed["tables"]["peak"][-3] ^= 1
        load(changed)
        page.get_by_text("The replay uses different controller bytes.",exact=True).wait_for()
        load(dict(payload,receipt="wrong"))
        page.get_by_text("Different V7 campaign receipt.",exact=True).wait_for()
        load(dict(payload,panel=next(p for p in panels if p!=panel)))
        page.get_by_text("Different V7 panel.",exact=False).wait_for()
        if panel == panels[-1]:
            loc("#swapEdition").click()
    for panel,url,row in examples:
        page.goto(url)
        page.get_by_text("Linked case",exact=True).wait_for()
        assert loc("#cursor").inner_text().startswith(str(row["tick"]+1)+" /")
        assert loc("#sample").inner_text().startswith("0 complete")
        archived = page.evaluate("([p,k]) => CP_MODELS_V7.panels[p].archived[k]",[panel,row["key"]])
        assert archived["number"] == row["number"]
        assert json.loads(download(page,"#save").read_bytes()) == archived


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo",type=Path,default=ROOT/"demo")
    demo = parser.parse_args().demo.resolve()
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(offline=True,reduced_motion="reduce",viewport={"width":1280,"height":860})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request",lambda r: errors.append(r.url) if not r.url.startswith("file:") else None)
        page.goto((demo/"prism.html").as_uri())
        assert page.locator("#report").is_visible(),(page.locator("#issue").inner_text(),errors)
        source = references(demo)
        panels = page.evaluate("Object.keys(CP_PRISM.panels)")
        seeds = page.evaluate("p => CP_PRISM.panels[p].seeds",panels[0])
        if source:
            assert panels==list(source["panels"])
        assert len(panels)>=2
        results = [check_panel(page,panel,source) for panel in panels]
        rows = sum(count for count,_ in results)
        examples = [item for _,archive in results for item in archive]
        check_live(page,examples,panels,seeds)
        browser.close()
    assert not errors, errors
    print(f"V7 offline checks passed. {len(panels)} panels, {rows:,} score rows, seed transitions, "
          f"eligible menus, first differences, Live lab and {len(examples)} archived examples verified.")


if __name__ == "__main__":
    main()
