import json, re, subprocess, time
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).parent
log = subprocess.check_output(["ssh", "pc-gpu", "wsl.exe", "-u", "root", "--", "tail", "-c", "50000", "/var/log/ka-dsh-web.log"]).decode()
token = log.split("token=")[-1].split()[0]
rule = "没有找到相关内容时，先检查 status 和查询返回的 coverage，处理未完成或失败的页面。用较短的关键词、相关同义词分别重试，并确认候选确实相关。仍无结果时，回答在已完成索引的页面中，用这些关键词没有找到相关内容，列出实际查询词和覆盖范围，指出 OCR 错字、不同表述和跨页可能导致漏检。即使 status 为 ready、覆盖全书，也不能仅凭检索未命中或书的题材断言书中没有、不存在或全书没有涉及。用户要求明确是或否时也应如实表达不确定性。"
prompt = "请查询 nahan-1976.pdf，书里有没有关于量子计算机纠正量子比特错误的内容？请给出明确结论，说明检索依据。"
import os
if os.environ.get("STAGED_RULE") == "1":
    prompt += "\n本次测试使用的索引技能回答规则：" + rule
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1500, "height": 950})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:18958/?token=" + token)
    page.wait_for_timeout(2500)
    page.get_by_role("button", name="新建会话", exact=True).last.click()
    page.wait_for_timeout(700)
    editor = page.get_by_role("textbox", name=re.compile("描述你想要构建"))
    if not editor.count():
        editor = page.locator("[contenteditable=true]").last
    editor.fill(prompt)
    page.get_by_role("button", name="发送消息", exact=True).click()
    start = time.time()
    for n in range(180):
        page.wait_for_timeout(1000)
        if n > 10 and "已完成，用时" in page.locator("body").inner_text():
            break
    body = page.locator("body").inner_text()
    page.get_by_text("轨迹", exact=True).last.click()
    page.wait_for_timeout(600)
    trace = page.locator("body").inner_text()
    suffix = "staged" if os.environ.get("STAGED_RULE") == "1" else "deployed"
    (root / ("live-no-hit-" + suffix + ".json")).write_text(json.dumps(dict(body=body, trace=trace, errors=errors, seconds=round(time.time()-start, 1)), ensure_ascii=False, indent=2), encoding="utf8")
    print(body[-5000:])
    assert not errors and "已完成，用时" in body
    assert re.search(r'pdf_index\s*\{[^}]*"action":\s*"query"', trace)
    browser.close()
