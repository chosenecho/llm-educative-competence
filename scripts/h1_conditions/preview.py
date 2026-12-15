"""Cross-check every illuminated window against the research team's executable example."""
import argparse
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "h1_tryout"))
from play import design


def check(page, step):
    rows = page.locator("#windows rect[width='33']").evaluate_all(
        """lamps=>lamps.map(node=>node.getAttribute('fill')==='url(#lit)'?'#':'.').join('')""")
    assert rows == "".join(design(step))


def run(save):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--disable-background-networking"])
        for w, h in [(1180,800), (375,812)]:
            page = browser.new_page(viewport=dict(width=w,height=h), offline=True)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto((HERE / "window.html").as_uri())
            check(page, 1)
            if save and w > 700:
                page.screenshot(path=save)
            for step in range(4):
                page.locator("#steps button").nth(step).click()
                check(page, step)
                page.locator("#switch").click()
                assert page.locator("#windows text").count() == 8
                page.locator("#options button").nth(step).click()
                assert "不同" in page.locator("#info").inner_text()
                if step % 2:
                    page.locator("#done").click()
                else:
                    page.locator("#options button").nth((step+2)%4).click()
                check(page, (step+2)%4)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.locator("#switch").click()
                check(page, step)
            page.locator("#done").click()
            assert page.locator("#steps").is_hidden()
            check(page, 3)
            page.locator("#stop").click()
            assert page.locator("button:visible").count() == 0
            assert page.evaluate("!localStorage.length && !sessionStorage.length")
            assert not errors, errors
            page.close()
            print("PASS window", w, h)
        browser.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", type=Path)
    run(p.parse_args().save)
