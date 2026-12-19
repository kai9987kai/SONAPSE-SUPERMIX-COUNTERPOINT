"""Exercise the V3 consistency viewer in offline Chromium with the published counts."""
import argparse
import csv
import hashlib
import io
import json
import statistics
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check(page, demo):
    page.goto((demo / "frontier.html").as_uri())
    loc = page.locator
    assert loc("#panel").is_visible(), loc("#issue").inner_text()
    data = json.loads(page.evaluate("JSON.stringify(globalThis.CP_FRONTIER)"))
    seeds, budgets, arms = data["seeds"], data["budgets"], data["arms"]
    assert loc(".edition a").last.get_attribute("href") == f"live.html#v3={seeds[0]},{data['primary']},predictive"
    primary, n, scores = data["primary"], data["n"], data["scores"]
    shifts = ("chain", "interrupt", "transfer")
    assert loc("#hash").inner_text() == data["receipt"]
    receipt = ROOT / "runs/v3/receipt.json"
    archived = None
    if demo == ROOT / "demo" and receipt.exists():
        assert hashlib.sha256(receipt.read_bytes()).hexdigest() == data["receipt"]
        archived = json.loads((receipt.parent / "scores.json").read_bytes())
        assert json.loads((receipt.parent / "decision.json").read_bytes()) == data["decision"]
        assert json.loads((receipt.parent / "contrast.json").read_bytes()) == data["contrast"]
        assert json.loads((receipt.parent / "selection.json").read_bytes())["winner"] == data["selection"]

    def counts(s, b, a, cells=shifts, metric="complete"):
        return sum(scores[str(s)][str(b)][a][c][metric] for c in cells)

    def close(node, fraction):
        shown = float(node.inner_text().rstrip("% pp"))
        assert abs(shown - 100 * fraction) <= 0.00501, (shown, fraction)

    def delta(s, b):
        return counts(s, b, "targeted") - counts(s, b, "predictive")

    denom = n * len(seeds) * len(shifts)
    for selector, arm in (("#targeted", "targeted"), ("#baseline", "predictive")):
        close(loc(selector), sum(counts(s, primary, arm) for s in seeds) / denom)
    close(loc("#gain"), sum(delta(s, primary) for s in seeds) / denom)
    for selector, peer in (("#pool", "random"), ("#best", data["selection"])):
        close(loc(selector), sum(counts(s, primary, "targeted") - counts(s, primary, peer)
                                 for s in seeds) / denom)
    close(loc("#cascade"), sum(counts(s, primary, "targeted", ["cascade"]) -
                               counts(s, primary, "predictive", ["cascade"])
                               for s in seeds) / (n * len(seeds)))
    assert loc(".interval").count() == 3
    loc("#rules summary").click()
    assert loc("#criteria article").count() == 2
    assert loc("#guardrails article").count() == 3
    for selector, key in (("#consistency", "consistent"), ("#promotion", "promotion")):
        assert ("passed" in loc(selector).inner_text()) == data["decision"][key]
    fixed = loc("#verdict").inner_text()
    assert loc("#matrix button").count() == len(seeds) * len(budgets)
    loc("#matrix [aria-pressed=true]").press("ArrowDown")
    assert loc("#seed").input_value() == str(seeds[1])
    loc("#matrix [aria-pressed=true]").press("ArrowUp")
    assert loc("#seed").input_value() == str(seeds[0])
    assert loc("#ranks .bar").count() == len(arms)
    for i, budget in enumerate(budgets):
        button = loc("#budgets button").nth(i)
        close(button.locator("strong"), sum(delta(s, budget) for s in seeds) / denom)
        button.click()
        assert loc("#launch").get_attribute("href") == f"live.html#v3={seeds[0]},{budget},predictive"

    loc("#reset").click()
    changes = [delta(s, primary) for s in seeds]
    median = float(loc("#median").inner_text().split()[1])
    assert abs(median - statistics.median(changes) * 100 / (n * len(shifts))) <= 0.00501
    for selector, extreme in (("#low", min), ("#high", max)):
        loc(selector).click()
        assert delta(int(loc("#seed").input_value()), primary) == extreme(changes)
    expected = {
        "wins": [s for s in seeds if delta(s, primary) > 0],
        "ties": [s for s in seeds if delta(s, primary) == 0],
        "losses": [s for s in seeds if delta(s, primary) < 0],
        "flips": [s for s in seeds if min(delta(s, b) for b in budgets) < 0 < max(delta(s, b) for b in budgets)],
    }
    assert [int(t.split()[0]) for t in loc("#tally span").all_text_contents()] == [
        len(expected[k]) for k in ("wins", "ties", "losses")]
    for key, matches in expected.items():
        loc("#filter").select_option(key)
        assert loc("#seed option").all_text_contents() == list(map(str, matches))
        assert loc("#detail").is_visible() == bool(matches)
    loc("#filter").select_option("all")
    loc("#matrix button").last.click()
    seed, budget = seeds[-1], budgets[-1]
    assert loc("#seed").input_value() == str(seed)
    loc("#metric").select_option("successes")
    loc("#cell").select_option("cascade")
    for arm in arms:
        if arm == "targeted":
            continue
        loc(f'button.rank[data-arm="{arm}"]').click()
        assert loc("#peer").input_value() == arm
        assert loc("#launch").get_attribute("href") == f"live.html#v3={seed},{budget},{arm}"
        row = loc("#cells .focus code").all_text_contents()
        assert list(map(int, row[:2])) == [
            counts(seed, budget, a, ["cascade"], "successes") for a in ("targeted", arm)]
    loc("#peer").select_option("predictive")
    loc("#seed").select_option(str(seeds[0]))
    assert loc("#verdict").inner_text() == fixed
    with page.expect_download() as download:
        loc("#export").click()
    records = csv.DictReader(io.StringIO(download.value.path().read_text(encoding="utf-8")))
    seen = set()
    for r in records:
        key = tuple(r[k] for k in ("seed", "replays", "method", "cell"))
        assert key not in seen
        seen.add(key)
        s, b, a, c = key
        for metric in ("groups", "complete", "successes"):
            assert int(r[metric]) == scores[s][b][a][c][metric]
            if archived is not None:
                assert int(r[metric]) == archived[s][b][a][c][metric]
    assert len(seen) == len(seeds) * len(budgets) * len(arms) * len(data["cells"])
    loc("#reset").click()
    assert loc("#cell").input_value() == "primary" and loc("#metric").input_value() == "complete"
    for width in (1024, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 810})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        assert loc("#matrix button").first.is_visible()
    if (demo / "live.html").is_file():
        loc("#peer").select_option("random")
        loc("#seed").select_option(str(seeds[-1]))
        loc("#budgets button").last.click()
        loc("#launch").click()
        loc("#lab").wait_for(state="visible")
        assert loc("#version").inner_text() == "V3"
        assert loc("#peer").input_value() == "random"
        assert loc("#seed").input_value() == str(seeds[-1])
        assert loc("#budget").input_value() == str(budgets[-1])
        assert page.evaluate("CP_MODELS_V3.receipt") == data["receipt"]
        if demo == ROOT / "demo":
            # Exercise both directions of the validation-winner comparison,
            # including the only non-equivalent primary Targeted model.
            for selector, method in (("#exWin","Weighted"),("#exLoss","Targeted")):
                page.goto((demo/"frontier.html").as_uri())
                loc(selector).click()
                loc("#lab").wait_for(state="visible")
                assert loc("#kind").inner_text() == "Shortest example"
                assert loc("#status").inner_text() == "Inspect"
                assert method + " missed" in loc("#notice").inner_text()
                assert loc("#sample").inner_text().startswith("0 complete")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert loc("#ta strong").inner_text() == "UNKNOWN"
            assert loc("#pa strong").inner_text() == loc("#ra strong").inner_text() == "LEFT"
            loc("#return").click()
            loc("#finish").click()
            with page.expect_download() as file:
                loc("#save").click()
            payload = json.loads(file.value.path().read_bytes())
            assert payload["format"] == "counterpoint.live.v3"
            assert payload["receipt"] == data["receipt"]
            loc("#file").set_input_files(file.value.path())
            page.get_by_text("Imported test", exact=True).wait_for()
            loc("#swapEdition").click()
            assert loc("#version").inner_text()=="V2"
            loc("#file").set_input_files(file.value.path())
            page.get_by_text("This file needs a matching replay version.",exact=False).wait_for()
            loc("#swapEdition").click()
            page.get_by_text("V3",exact=True).wait_for()
            assert loc("#seed").input_value() == str(seeds[0])
    return len(seen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", type=Path, default=ROOT / "demo")
    demo = parser.parse_args().demo.resolve()
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(offline=True, viewport={"width": 1280, "height": 840})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(r.url) if not r.url.startswith("file:") else None)
        rows = check(page, demo)
        browser.close()
    assert not errors, errors
    print(f"V3 offline viewer passed. Verified filters, seed gains, model links and {rows:,} CSV rows.")


if __name__ == "__main__":
    main()
