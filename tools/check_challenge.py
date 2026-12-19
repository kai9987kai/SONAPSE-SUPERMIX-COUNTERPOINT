"""Exercise the offline comparison using the sealed scores and the live replay reader."""
import csv
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from check_live import check_trace, download
from trace_dominance import compare

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/v2"
URL = (ROOT / "demo/challenge.html").as_uri()


def check(page, folder):
    loc = page.locator
    archived = json.loads((RUN / "scores.json").read_bytes())
    primary = json.loads((RUN / "contrast.json").read_bytes())["primary"]
    assert loc("#hash").text_content() == hashlib.sha256((RUN / "receipt.json").read_bytes()).hexdigest()
    assert loc("#peer").input_value() == primary["comparator"]
    fixed = loc("#hero strong").all_text_contents()
    assert fixed == ["23.80%", "13.54%", f"{100 * primary['gain']:+.2f} pp"]
    assert loc("#seeds button").count() == 10
    assert loc("#ranks .bar").count() == 8
    assert loc("#budgets button").count() == 4
    assert "5 wins · 3 ties · 2 losses" in loc("#sensitivity").inner_text()
    assert loc("#pair option").count() == 1152
    # Independently enumerate all single-history relations. Exercise the actual
    # in-browser search and verify its reset control for every result.
    expected = compare(RUN)
    results = page.evaluate("""() => {
        const d = CP_LIVE, rows=[];
        for (const seed of d.seeds) for (const budget of d.budgets) {
            const m = d.models[seed][budget];
            for (const peer of Object.keys(m).filter(x => x !== "targeted")) {
                const [targeted,other]=LiveEngine.distinguish(d.reference,m.targeted,m[peer]);
                for (const word of [targeted,other].filter(Boolean)) {
                    const query = word.at(-1);
                    if (query < 9 || query > 11 || word.length > 256) throw Error("unplayable example");
                    for (const table of [m.targeted,m[peer]]) {
                        if (LiveEngine.machine(table)(0,query).output !== 3) throw Error("bad reset control");
                    }
                }
                rows.push({seed,budget,peer,targeted,other});
            }
        }
        return rows;
    }""")
    assert len(results) == 280 and results == expected
    assert loc("#witnesses code").first.text_content() == "SET_A0 → ARM → SWAP → QUERY_B"
    loc("#witnesses a").first.click()
    page.get_by_text("Linked case", exact=True).wait_for()
    example = json.loads(download(page, "#save", folder))
    assert example["words"] == [[0,4,6,10],[12,12,12,10]]
    check_trace(example, download(page, "#trace", folder))
    page.goto(URL)
    loc("#pick").select_option("211")
    assert loc("#witnesses a").count() == 1
    assert "plus others" in loc("#claim").inner_text()
    loc("#reset").click()
    for idx, cell in enumerate(("id", "unknown", "chain", "interrupt", "transfer")):
        loc("#cell").select_option(cell)
        loc("#budgets button").nth(idx % 4).click()
        loc("#peer").select_option(index=idx+1)
        assert loc("#pair option").count() == 384
        assert loc("#hero strong").all_text_contents() == fixed
    records = list(csv.DictReader(io.StringIO(download(page, "#download", folder).decode())))
    assert len(records) == 80
    for r in records:
        assert (r["cell"], r["labels"], r["replays"]) == ("transfer", "161", "4")
        expected = archived[r["seed"]]["4"][r["method"]]["transfer"]
        assert int(r["complete_pairs"]) == expected["complete"]
        assert int(r["both_correct"]) == expected["successes"]
    loc("#reset").click()
    loc("#metric").select_option("successes")
    loc("#filter").select_option("win")
    # Both make intermediate errors on #788. Only Targeted recovers at the end.
    loc("#pair").select_option(label="Chain 20 · #788")
    assert loc("#diagnosis strong").all_text_contents() == ["Targeted · Pass", "Predictive · Fail"]
    assert loc("#diagnosis .miss").count() == 1
    terminal = json.loads(download(page, "#save", folder))
    assert terminal["tick"] == len(terminal["words"][0])-1
    loc("#reset").click()
    loc("#seeds button").nth(1).click()
    assert loc("#pick").input_value() == "127"
    loc("#filter").select_option("loss")
    assert loc("#diagnosis strong").all_text_contents() == ["Targeted · Fail", "Predictive · Pass"]
    pair = json.loads(download(page, "#save", folder))
    assert pair["seed"] == "127" and pair["budget"] == "16" and pair["peer"] == "predictive"
    assert f"First error · {pair['tick'] + 1} ·" in loc("#diagnosis").inner_text()
    loc("#open").click()
    page.get_by_text("Linked case", exact=True).wait_for()
    assert loc("#status").inner_text() == "Inspect"
    assert loc("#cursor").inner_text().startswith(str(pair["tick"]+1) + " /")
    assert loc("#sample").inner_text().startswith("0 complete")
    assert json.loads(download(page, "#save", folder)) == pair
    check_trace(pair, download(page, "#trace", folder))
    assert loc("#adopt").is_visible()
    loc("#editor summary").click()
    loc("#copy").click()
    loc("#custom").click()
    assert json.loads(download(page, "#save", folder))["seed"] == "127"
    loc("#file").set_input_files({"name": "test.json", "mimeType": "application/json",
                                  "buffer": json.dumps(terminal).encode()})
    page.get_by_text("Imported test", exact=True).wait_for()
    check_trace(terminal, download(page, "#trace", folder))
    assert loc("#sample").inner_text().startswith("0 complete")
    assert not loc("#adopt").is_visible()
    page.goto(URL)
    loc("#pick").select_option("193")
    loc("#peer").select_option("adaptive")
    loc("#open").click()
    loc("#adopt").click()
    assert loc("#status").inner_text() == "Live"
    assert loc("#seed").input_value() == "193" and loc("#peer").input_value() == "adaptive"
    assert loc("#other").inner_text() == "Adaptive"


def main():
    errors = []
    with sync_playwright() as pw, TemporaryDirectory() as tmp:
        browser = pw.chromium.launch()
        for width in (1280, 390, 320):
            page = browser.new_page(offline=True, viewport={"width": width, "height": 880})
            page.set_default_timeout(5000)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(URL)
            assert page.locator("#app").is_visible(), page.locator("#problem").text_content()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            assert not errors, errors
            if width == 1280:
                check(page, Path(tmp))
            else:
                page.locator("#filter").select_option("win")
                page.locator("#open").click()
                page.get_by_text("Linked case", exact=True).wait_for()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            assert not errors, errors
            page.close()
        browser.close()
    print("Comparison, filters, CSV counts, terminal recovery, live handoff and mobile layout passed")


if __name__ == "__main__":
    main()
