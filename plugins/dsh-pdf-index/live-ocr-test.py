import re, time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("plugins/dsh-pdf-index/live-ocr-result.json")
log = (
    __import__("subprocess")
    .check_output(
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
    )
    .decode()
)
token = log.split("token=")[-1].split()[0]
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 1500, "height": 950})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:18958/?token=" + token)
    page.wait_for_timeout(2500)
    page.get_by_role("button", name="新建会话", exact=True).last.click()
    page.wait_for_timeout(700)
    editor = page.get_by_role("textbox", name=re.compile("描述你想要构建"))
    if not editor.count():
        editor = page.locator("[contenteditable=true]").last
    prompt = "在 reading-scan-demo.pdf 中查找 bridge，告诉我相关页码，然后打开讲桥改变人们相遇方式的原页。先用索引查询，必要时再查看原页。"
    editor.fill(prompt)
    page.get_by_role("button", name="发送消息", exact=True).click()
    start = time.time()
    for _ in range(90):
        page.wait_for_timeout(1000)
        if "已完成，用时" in page.locator("body").inner_text() and _ > 10:
            break
    body = page.locator("body").inner_text()
    page.get_by_text("轨迹", exact=True).last.click()
    page.wait_for_timeout(600)
    trace = page.locator("body").inner_text()
    body += "\n" + trace
    result = {
        "seconds": round(time.time() - start, 1),
        "page": page.get_by_role("spinbutton", name="页码").input_value()
        if page.get_by_role("spinbutton", name="页码").count()
        else None,
        "body": body[-20000:],
        "errors": errors,
    }
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    for action in ["ingest", "query"]:
        assert re.search(r'pdf_index\s*\{[^}]*"action":\s*"' + action + r'"', trace), (
            trace
        )
    assert "第 2 页 · 文件页序" in body and "已完成，用时" in body
    assert '"source":"ocr"' in trace.replace(" ",""), trace
    assert not errors, errors
    page.screenshot(path="plugins/dsh-pdf-index/live-ocr-preview.png")
    print(
        json.dumps(
            {"seconds": result["seconds"], "page": result["page"], "errors": errors}
        )
    )
    b.close()

