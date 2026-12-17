import json, re, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path("plugins/dsh-pdf-index")
log = subprocess.check_output(
    [
        "ssh",
        "pc-gpu",
        "wsl.exe",
        "-u",
        "root",
        "--",
        "tail",
        "-c",
        "50000",
        "/var/log/ka-dsh-web.log",
    ]
).decode()
token = log.split("token=")[-1].split()[0]
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 1500, "height": 950})
    page.goto("http://127.0.0.1:18958/?token=" + token)
    page.wait_for_timeout(2500)
    page.get_by_text("比对两份PDF桥段原文", exact=True).first.click()
    page.wait_for_timeout(6000)
    body = page.locator("body").inner_text()

    assert "内容一致" in body
    page.screenshot(path=str(root / "live-visual-preview.png"))
    page.get_by_text("轨迹", exact=True).last.click()
    page.wait_for_timeout(800)
    trace = page.locator("body").inner_text()
    (root / "trace.txt").write_text(trace, encoding="utf8")
    for action in ["ingest", "query", "pages"]:
        assert re.search(r'pdf_index\s*\{[^}]*"action":\s*"' + action + r'"', trace), (
            trace
        )
    assert re.search(r'reading_document\s*\{[^}]*"action":\s*"open"', trace), trace
    assert '"page":2' in trace and '"visible":true' in trace
    (root / "live-visual-result.json").write_text(
        json.dumps(
            {"passed": True, "body": body, "trace": trace}, ensure_ascii=False, indent=2
        ),
        encoding="utf8",
    )
    page.screenshot(path=str(root / "live-visual-preview.png"))
    b.close()
    print(
        "Existing completed real-model session PASS, ingest query pages and reader page 2 verified"
    )
