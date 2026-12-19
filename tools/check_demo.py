"""Optional integration test of the actual file:// viewer. Requires installed Chromium."""
import argparse
from pathlib import Path
from hashlib import sha256
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    table = (ROOT / "runs/v1/11/targeted.cpt").read_bytes()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        for width, height in ((1360, 950), (390, 844)):
            page = browser.new_page(viewport={"width": width, "height": height}, offline=True)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto((ROOT / "demo/index.html").as_uri())
            page.locator("#viewer").wait_for()
            page.locator("summary").click()
            assert page.locator("#digest").inner_text().endswith(sha256(table).hexdigest())
            page.locator("summary").click()
            page.evaluate("window.scrollTo(0,0)")
            assert bytes(page.evaluate("CPT_MODEL.bytes")) == table
            assert page.locator(".action").all_text_contents() == ["LEFT", "RIGHT"]
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=out / f"demo-{width}.png", full_page=True)
            page.locator("#merge").click(force=True)
            assert "step 12" in page.locator("#result").inner_text()
            assert page.locator(".action").all_text_contents() == ["LEFT", "LEFT"]
            page.locator("#back").click()
            assert page.locator(".action").all_text_contents() == ["WAIT", "WAIT"]
            page.keyboard.press("m")
            page.locator("#jump").click()
            assert page.locator(".action").all_text_contents() == ["LEFT", "RIGHT"]
            page.locator(".page-link").click()
            page.locator("#results").wait_for(timeout=5000)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.locator("#status").inner_text() == "FAIL"
            assert "48.3%" in page.locator("#unknown").inner_text()
            assert "99,840" in page.locator("#mapping").inner_text()
            page.screenshot(path=out / f"results-{width}.png", full_page=True)
            for index in ("1", "2", "3", "0"):
                page.locator("#cohort").select_option(index)
                assert page.locator("#bySeed .seed").count() == 5
                assert page.locator("#sensors .controlRow").count() == 3
            for i in range(page.locator("#method option").count()):
                page.locator("#method").select_option(index=i)
                page.locator("#end").click()
                page.locator("#error").click()
                assert "First error" in page.locator("#position").inner_text()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.locator(".page-link").click()
            page.locator("#viewer").wait_for()
            assert not errors, errors
            page.close()
        browser.close()
    print("Offline calibration, state merge, recovery and byte identity passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "build/screens")
    run(parser.parse_args().out)
