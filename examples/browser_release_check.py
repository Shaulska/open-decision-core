"""Optional browser acceptance check; playwright is not a core dependency."""
import json
from pathlib import Path
import tempfile

from playwright.sync_api import sync_playwright
from odc import verify

ROOT = Path(__file__).resolve().parents[1]


def main():
    cases = json.loads((ROOT / "examples/bea/results.json").read_text())["cases"]
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as p:
        browser = p.chromium.launch(channel="chromium")
        for filename in ("examples/bea/index.html", "site/index.html"):
            for case in cases:
                # Isolate each user download from browser multi-download quotas.
                page = browser.new_page(accept_downloads=True, viewport={"width": 1440, "height": 900})
                errors = []
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.goto((ROOT / filename).as_uri())
                page.select_option("#mode", "PROVIDER_ASOF")
                page.select_option("#quarter", case["quarter"])
                page.select_option("#cutoff", case["cutoff_stage"])
                page.select_option("#version", case["selected_stage"])
                page.select_option("#mode", case["mode"])
                assert page.locator("#verdict").inner_text() == case["receipt"]["status"], case["id"]
                try:
                    with page.expect_download(timeout=15000) as download:
                        page.click("#export")
                except Exception as exc:
                    raise AssertionError((filename, case["id"], page.url, errors)) from exc
                target = Path(directory) / "export.json"
                download.value.save_as(target)
                export = json.loads(target.read_text())
                assert export["receipt"] == case["receipt"]
                assert export["bundle"]["decisions"] == [case["decision"]]
                assert verify(export["bundle"], export["receipt"]), case["id"]
                assert not errors, errors
                if case is cases[-1]:
                    for width in (1440, 768, 390, 320):
                        page.set_viewport_size({"width": width, "height": 900})
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (filename, width, page.evaluate("({width: innerWidth, scroll: document.documentElement.scrollWidth, elements: [...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>[e.tagName,e.id,e.className]).slice(0,20)})"))
                page.close()
            print(f"{filename}: {len(cases)} browser exports verified; 4 widths checked")
        browser.close()


if __name__ == "__main__":
    main()
