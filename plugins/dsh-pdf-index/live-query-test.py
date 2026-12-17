import json,re,time,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).parent
log=subprocess.check_output(["ssh","pc-gpu","wsl.exe","-u","root","--","tail","-c","50000","/var/log/ka-dsh-web.log"]).decode()
token=log.split("token=")[-1].split()[0]
prompt="请在 nahan-1976.pdf 找过年前来家里、脖子戴着银圈的小孩出场的段落，查询繁体词「銀項圈」，并用 pdf_index 的 pages 看候选原页确认，报告 PDF 文件页码。"
with sync_playwright() as p:
 b=p.chromium.launch();page=b.new_page(viewport={"width":1500,"height":950});errors=[]
 page.on("pageerror",lambda e:errors.append(str(e)))
 page.goto("http://127.0.0.1:18958/?token="+token);page.wait_for_timeout(2500)
 page.get_by_role("button",name="新建会话",exact=True).last.click();page.wait_for_timeout(700)
 editor=page.get_by_role("textbox",name=re.compile("描述你想要构建"))
 if not editor.count():editor=page.locator("[contenteditable=true]").last
 editor.fill(prompt);page.get_by_role("button",name="发送消息",exact=True).click();start=time.time()
 for n in range(300):
  page.wait_for_timeout(1000)
  if n>10 and "已完成，用时" in page.locator("body").inner_text():break
 body=page.locator("body").inner_text();page.get_by_text("轨迹",exact=True).last.click();page.wait_for_timeout(600);trace=page.locator("body").inner_text()
 result=dict(seconds=round(time.time()-start,1),body=body,trace=trace,errors=errors)
 (root/"live-query-confirm-result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
 page.screenshot(path=str(root/"live-query-confirm-preview.png"))
 print(body[-10000:]);print("TRACE",trace[-18000:])
 assert not errors,errors
 assert "已完成，用时" in body
 for action in ["query","pages"]:assert re.search(r'pdf_index\s*\{[^}]*"action":\s*"'+action+r'"',trace),trace
 b.close()
