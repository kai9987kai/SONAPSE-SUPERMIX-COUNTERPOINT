"""Optional offline browser test of the v2 lab, including byte-level trace replays."""
import argparse
import csv
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from challenge import domain
from counterpoint.export import decode


def download(page, selector, folder):
    with page.expect_download() as response:
        page.locator(selector).click()
    target = folder / response.value.suggested_filename
    response.value.save_as(target)
    return target.read_bytes()


def check_trace(payload, raw):
    records = list(csv.DictReader(io.StringIO(raw.decode())))
    assert len(records) == 6 * (payload["tick"] + 1)
    tables = {m: decode(bytes(b)) for m, b in payload["tables"].items()}
    for side, word in zip("AB", payload["words"]):
        expected = domain.trace(word)
        for arm, table in tables.items():
            state = 0
            rows = [r for r in records if r["history"] == side and r["method"] == arm]
            assert len(rows) == payload["tick"] + 1
            for tick, row in enumerate(rows):
                assert row["input"] == domain.EVENTS[word[tick]]
                assert int(row["state_before"]) == state
                state, action = table[state][word[tick]]
                assert int(row["state_after"]) == state
                assert row["action"] == domain.ACTIONS[action]
                assert row["expected"] == domain.ACTIONS[expected[tick]]
                assert int(row["wrong"]) == (action != expected[tick])


def check(page, folder):
    loc = page.locator
    assert loc("#status").inner_text() == "Paused"
    loc("#finish").click()
    assert loc("#sample").inner_text().startswith("1 complete")
    raw = download(page, "#save", folder)
    pair = json.loads(raw)
    check_trace(pair, download(page, "#trace", folder))
    loc("#ribbon button").first.click()
    loc("#finish").click()
    assert loc("#sample").inner_text().startswith("1 complete")
    loc("#restart").click()
    loc("#finish").click()
    assert download(page, "#save", folder) == raw
    loc("#editor summary").click()
    loc("#custom").click()
    loc("#finish").click()
    assert loc("#ra strong").inner_text() == "RIGHT"
    assert loc("#rb strong").inner_text() == "LEFT"
    assert loc("#sample").inner_text().startswith("1 complete")
    loc("#wordA").fill("0 4 7 9 999")
    loc("#custom").click()
    assert "Unknown event" in loc("#invalid").inner_text()
    loc("#return").click()

    # Histories with empty registers and distinct edit flags cannot be
    # separated by one question. Check the shortest legal probe.
    loc("#wordA").fill("ARM QUERY_A")
    loc("#wordB").fill("CANCEL QUERY_A")
    loc("#custom").click()
    loc("#probe").click()
    assert "SET_A0 → SWAP → QUERY_A" in loc("#explanation").inner_text()
    loc("#append").click()
    loc("#finish").click()
    assert loc("#ra strong").inner_text() == "UNKNOWN"
    assert loc("#rb strong").inner_text() == "LEFT"
    assert loc("#sample").inner_text().startswith("1 complete")
    loc("#return").click()

    def upload(content):
        loc("#file").set_input_files({"name": "pair.json", "mimeType": "application/json", "buffer": content})

    upload(raw)
    page.get_by_text("Imported test", exact=True).wait_for()
    assert download(page, "#save", folder) == raw
    pair["tables"]["targeted"][-1] = 99
    upload(json.dumps(pair).encode())
    page.get_by_text("different controller bytes", exact=False).wait_for()
    loc("#return").click()
    loc("#speed").select_option("250")
    loc("#budget").select_option(index=0)
    loc("#peer").select_option("uniform")
    loc("#stop").check()
    loc("#settings button").click()
    page.wait_for_function("document.getElementById('status').innerText === 'Paused'")
    assert "First error" in loc("#notice").inner_text()
    loc("#stop").uncheck()
    loc("#play").click()
    page.wait_for_function("document.getElementById('sample').innerText.includes('Last 100')", timeout=30000)
    loc("#play").click()
    assert 0 < loc("#failures button").count() <= 8
    loc("#failures button").first.click()
    assert "First error" in loc("#notice").inner_text()
    rows = list(csv.DictReader(io.StringIO(download(page, "#csv", folder).decode())))
    assert len(rows) == 200
    paired = [(int(a["clean_trace"]), int(b["clean_trace"])) for a,b in zip(rows[::2],rows[1::2])]
    wins, losses = paired.count((1,0)), paired.count((0,1))
    assert wins + losses > 0
    assert loc("#won").inner_text().startswith(f"Targeted only · {wins}")
    assert loc("#lost").inner_text().startswith(f"Uniform only · {losses}")
    assert loc("#draws").inner_text() == f"{paired.count((1,1))} both pass · {paired.count((0,0))} both miss"
    assert loc("#lead").inner_text().endswith(f"{wins-losses:.1f} pp")
    loc("#won" if wins else "#lost").click()
    assert "First error" in loc("#notice").inner_text()
    loc("#return").click()
    assert loc("#status").inner_text() == "Paused"
    before = loc("#sample").inner_text()
    linked = {k: pair[k] for k in ("seed", "budget", "peer", "number", "words", "tick")}
    live_url = page.url
    page.goto(live_url + "#case=" + quote(json.dumps(linked)))
    page.get_by_text("Linked case", exact=True).wait_for()
    assert loc("#sample").inner_text() == before
    assert loc("#status").inner_text() == "Inspect"
    assert loc("#cursor").inner_text().startswith(str(linked["tick"]+1) + " /")
    loc("#return").click()
    page.goto(live_url + "#case=" + quote(json.dumps(dict(linked, tables="bogus"))))
    page.get_by_text("Invalid case link", exact=False).wait_for()
    assert loc("#sample").inner_text() == before


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--demo", type=Path, default=ROOT / "demo")
    args = p.parse_args()
    errors = []
    with sync_playwright() as pw, TemporaryDirectory() as tmp:
        browser = pw.chromium.launch()
        for width in (1280, 390, 320):
            page = browser.new_page(offline=True, reduced_motion="reduce",
                                    viewport={"width": width, "height": 880})
            page.set_default_timeout(4500)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto((args.demo.resolve() / "live.html").as_uri())
            assert not page.locator("#failure").is_visible(), page.locator("#failure").inner_text()
            assert page.locator("#lab").is_visible()
            if width == 1280:
                check(page, Path(tmp))
            else:
                page.locator("#finish").click()
                page.locator("#inspect summary").click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors, errors
            page.close()
        browser.close()
    print("Live controls, trace parity, JSON guard, CSV, bounded stream and mobile layout passed")


if __name__ == "__main__":
    main()
