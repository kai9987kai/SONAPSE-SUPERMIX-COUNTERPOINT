"""Verify the V4 offline budget viewer, loss exports and Live lab handoff."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ("relay", "rearm", "recovery", "masked")


def download(page, selector):
    with page.expect_download() as file:
        page.locator(selector).click()
    return file.value.path()


def compare(node, fraction):
    shown = float(node.inner_text().rstrip(" pp%"))
    assert abs(shown - 100 * fraction) < .00501, (shown, fraction)


def check(page, demo):
    loc = page.locator
    page.goto((demo / "focus.html").as_uri())
    assert loc("#panel").is_visible(), loc("#issue").inner_text()
    data = json.loads(page.evaluate("() => {const {scores,probes,...meta}=CP_FOCUS; return JSON.stringify(meta)}"))
    seeds, budgets, arms, cells = (data[k] for k in ("seeds", "budgets", "arms", "cells"))
    exact = data["exact"]
    root = ROOT / "runs/v4"
    assert loc("#hash").inner_text() == data["receipt"]
    if demo == ROOT / "demo" and (root / "receipt.json").exists():
        assert hashlib.sha256((root / "receipt.json").read_bytes()).hexdigest() == data["receipt"]
        for key in ("decision", "contrast"):
            assert json.loads((root / f"{key}.json").read_bytes()) == data[key]
        assert json.loads((root / "selection.json").read_bytes())["winner"] == data["selection"]
        products = json.loads((root / "products.json").read_bytes())
        for s, by_budget in exact.items():
            for b, by_arm in by_budget.items():
                for a, value in by_arm.items():
                    assert value == (products[s][b][a]["witness"] == [])
        with gzip.open(root / "scores.json.gz") as stream:
            scores = json.load(stream)
    else:
        scores = json.loads(page.evaluate("JSON.stringify(CP_FOCUS.scores)"))

    def counts(s, b, arm):
        return sum(scores[str(s)][str(b)][arm][c]["complete"] for c in PRIMARY)

    denom = sum(scores[str(seeds[0])]["4"]["targeted"][c]["groups"] for c in PRIMARY)
    assert loc("#peer").input_value() == "weighted"
    ledger = page.evaluate("Boolean(CP_FOCUS.probes)")
    assert loc("#ledger").is_visible() == ledger
    if ledger:
        loc("#ledger summary").click()
        assert loc("#probes .purchase").count() == 8
    assert loc("#budgets button").count() == len(budgets)
    assert loc("#ranking .method").count() == len(arms)
    assert loc("#curve polyline").count() == 1
    for selector, key in (("#consistency", "consistent"), ("#promotion", "promotion")):
        assert ("passed" in loc(selector).inner_text()) == data["decision"][key]
    fixed = loc("#headline").inner_text()
    loc("#evidence summary").click()
    assert loc("#tests .gate").count() == 4
    loc("#uncertainty summary").click()
    for b in ("1", "2", "4", "8"):
        loc("#focal").select_option(b)
        assert loc("#intervals .bounds").count() == len(arms)-1
        assert loc("#intervals code").count() == 3*(len(arms)-1)
    expected = {}
    for i, b in enumerate(budgets):
        loc("#budgets button").nth(i).click()
        changes = [counts(s, b, "targeted") - counts(s, b, "weighted") for s in seeds]
        gain = sum(changes) / (len(seeds) * denom)
        compare(loc("#numbers strong").nth(2), gain)
        wtl = [sum(v > 0 for v in changes), changes.count(0), sum(v < 0 for v in changes)]
        assert loc("#numbers strong").last.inner_text() == " / ".join(map(str, wtl))
        losses_button = loc("#lossBar button").nth(i)
        assert losses_button.inner_text() == f"{wtl[2]}L"
        assert losses_button.is_disabled() == (wtl[2] == 0)
        if b in (4, 8):
            idx = (4, 8).index(b)
            compare(loc("#highlights .metricRow strong").nth(idx), gain)
            assert [int(x.split()[0]) for x in loc(".outcomes").nth(idx).locator("span").all_text_contents()] == wtl
            compare(loc(f'#matched [data-budget="{b}"] strong'), data["contrast"][str(b)]["matched"]["gain"])
        expected.update({(s, b): d for s, d in zip(seeds, changes) if d < 0})
    if expected:
        loc("#lossBar button:enabled").first.click()
        assert loc("#filters [value=loss]").get_attribute("aria-pressed") == "true"
    else:
        loc("#filters [value=loss]").click()
    loc("#every").check()
    assert loc("#seedList button").count() == len(expected)
    if expected:
        with download(page, "#exportLoss").open(encoding="utf-8", newline="") as f:
            losses = list(csv.DictReader(f))
        assert len(losses) == len(expected)
        assert {(int(r["seed"]), int(r["replays"])): int(r["targeted"])-int(r["baseline"])
                for r in losses} == expected
        assert all(r["peer"] == "weighted" and r["task"] == "primary" and r["metric"] == "complete"
                   and int(r["denominator"]) == denom and float(r["gain_pp"]) < 0 for r in losses)
        assert loc("#example").get_attribute("href").startswith("live.html?example=peer#v4=")
    else:
        assert loc("#exportLoss").is_disabled()
    matched = {(s, b): counts(s, b, "targeted") - counts(s, b, "matched") for s in seeds for b in budgets}
    matched_losses = {k: v for k, v in matched.items() if v < 0}
    assert loc("#seeLosses").is_visible() == bool(matched_losses)
    if matched_losses:
        loc("#seeLosses").click()
        assert loc("#seedList button").count() == len(matched_losses)
        assert loc("#example").get_attribute("href").startswith("live.html?example=peer#v4=")
        with download(page, "#exportLoss").open(encoding="utf-8", newline="") as f:
            losses = list(csv.DictReader(f))
        assert len(losses) == len(matched_losses)
        assert {(int(r["seed"]), int(r["replays"])): int(r["targeted"])-int(r["baseline"])
                for r in losses} == matched_losses
        assert all(r["peer"] == "matched" for r in losses)
    loc("#compareMatched").click()
    assert loc("#peer").input_value() == "matched"
    loc("#rates").click()
    assert loc("#curve polyline").count() == 2
    for arm in arms:
        if arm == "targeted":
            continue
        loc(f'button.method[data-arm="{arm}"]').click()
        assert loc("#peer").input_value() == arm
    loc("#metric").select_option("successes")
    loc("#task").select_option("relay")
    assert loc("#breakdown .focus").count() == 1
    loc("#seed").select_option(str(seeds[-1]))
    row = scores[str(seeds[-1])]["4"]
    assert [int(v) for v in loc("#breakdown .focus code").all_text_contents()[:2]] == [
        row[arm]["relay"]["successes"] for arm in ("targeted", arms[-1])]
    loc("#metric").select_option("exact")
    assert loc("#task").is_disabled()
    compare(loc("#numbers strong").first, sum(exact[str(s)]["4"]["targeted"] for s in seeds)/len(seeds))
    assert loc("#headline").inner_text() == fixed
    with download(page, "#export").open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        count = 0
        for seed in map(str, seeds):
            for b in map(str, budgets):
                for arm in arms:
                    for cell in cells:
                        r = next(reader)
                        assert [r[k] for k in ("seed", "replays", "method", "cell")] == [seed, b, arm, cell]
                        for k in ("groups", "complete", "successes"):
                            assert int(r[k]) == scores[seed][b][arm][cell][k]
                        assert int(r["exact"]) == exact[seed][b][arm]
                        count += 1
        assert next(reader, None) is None
    loc("#reset").click()
    assert loc("#task").input_value() == "primary"
    loc("#seedList button").first.click()
    loc("#seedList [aria-pressed=true]").press("ArrowDown")
    assert loc("#seedList button").nth(1).get_attribute("aria-pressed") == "true"
    for width in (980, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 880})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width

    loc("#peer").select_option("matched")
    loc("#budgets button").last.click()
    loc("#seed").select_option(str(seeds[-1]))
    assert loc("#launch").get_attribute("href") == f"live.html#v4={seeds[-1]},{budgets[-1]},matched"
    if ledger:
        assert loc("#probes .purchase").count() == 2 * budgets[-1]
        orders = page.evaluate("s => CP_FOCUS.probes[s]", seeds[-1])
        labels = list(zip(orders["targeted"], orders["matched"]))
        differences = sum(x[0] != y[0] for x, y in labels)
        assert loc("#probes .distinct").count() == differences
        loc("#different").check()
        assert loc("#probes .purchase").count() == differences
        with download(page, "#exportProbes").open(encoding="utf-8", newline="") as f:
            purchased = list(csv.DictReader(f))
        assert len(purchased) == len(labels) == 2 * budgets[-1]
        for i, (row, (left, right)) in enumerate(zip(purchased, labels)):
            assert int(row["label_number"]) == 154+i and row["peer"] == "matched"
            assert [row["targeted_input"], row["targeted_answer"]] == left
            assert [row["peer_input"], row["peer_answer"]] == right
            assert int(row["same_question"]) == int(left[0] == right[0])
    examples = loc("#archived a").evaluate_all("links => links.map(x => x.href)")
    loc("#launch").click()
    loc("#lab").wait_for(state="visible")
    assert loc("#version").inner_text() == "V4"
    assert loc("#report").get_attribute("href") == "focus.html"
    assert loc("#seed").input_value() == str(seeds[-1]) and loc("#budget").input_value() == str(budgets[-1])
    assert loc("#peer").input_value() == "matched"
    if ledger and demo == ROOT / "demo" and (root / "receipt.json").exists():
        events, actions = page.evaluate("[CP_MODELS_V4.events,CP_MODELS_V4.actions]")
        with gzip.open(root / str(seeds[-1]) / "labels.json.gz") as f:
            recorded = json.load(f)
        for arm in arms:
            assert orders[arm] == [[" ".join(events[i] for i in word), actions[y]]
                                   for word, y in recorded["arms"][arm]["labels"]]
    loc("#finish").click()
    payload = json.loads(download(page, "#save").read_bytes())
    assert payload["format"] == "counterpoint.live.v4" and payload["receipt"] == data["receipt"]

    def load(record):
        loc("#file").set_input_files({"name":"pair.json", "mimeType":"application/json",
                                      "buffer":json.dumps(record).encode()})
    load(payload)
    page.get_by_text("Imported test", exact=True).wait_for()
    load(dict(payload, receipt="wrong"))
    page.get_by_text("Different V4 campaign receipt.", exact=True).wait_for()
    load(dict(payload, format="counterpoint.live.v3"))
    page.get_by_text("This file needs a matching replay version.", exact=False).wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if page.evaluate("!!CP_MODELS_V4.archived"):
        assert len(examples) == 3
        for url, tick, method in zip(examples,(12,31,14),("Targeted","Matched","Weighted")):
            page.goto(url)
            page.get_by_text("Linked case",exact=True).wait_for()
            assert loc("#cursor").inner_text().startswith(str(tick)+" /")
            assert method in loc("#notice").inner_text()
            with download(page, "#save").open(encoding="utf-8") as f:
                record = json.load(f)
            assert record == page.evaluate("CP_MODELS_V4.archived[new URLSearchParams(location.search).get('archive')]")
    return count, len(expected), len(matched_losses)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", type=Path, default=ROOT / "demo")
    demo = parser.parse_args().demo.resolve()
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(offline=True, reduced_motion="reduce", viewport={"width":1280,"height":860})
        page.set_default_timeout(30000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(r.url) if not r.url.startswith("file:") else None)
        rows, losses, matched_losses = check(page, demo)
        browser.close()
    assert not errors, errors
    print(f"V4 offline viewer passed. {rows:,} score rows, {losses:,} losses vs Weighted, "
          f"{matched_losses:,} vs Matched, charts and Live lab verified.")


if __name__ == "__main__":
    main()
