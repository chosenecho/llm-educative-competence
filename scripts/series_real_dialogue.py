"""Run on the compute worker. No response or tool-call mocks."""
import json,time,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
B=Path('/opt/ka-dsh-lab/home/lab/series-isolated/writing')
O=Path('/mnt/d/Compute/ka-review-20261217/evidence/dialogue');O.mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch();q=b.new_page(viewport={'width':1440,'height':900})
 token=(B/'logs/web.log').read_text().split('18970/?token=')[-1].split()[0]
 q.goto('http://127.0.0.1:18970/?token='+token,wait_until='networkidle');q.wait_for_timeout(700)
 if q.get_by_text('Continue',exact=True).count():q.get_by_text('Continue',exact=True).click();q.wait_for_timeout(400)
 q.get_by_text('New Session',exact=True).last.click();q.wait_for_timeout(700)
 prompt=sys.argv[1] if len(sys.argv)>1 else '请为我创建一篇三段短文，主题是雨后的老街，保存为 real-flash.md，并在旁边展开供我编辑。请实际创建文件和展示，不要只在聊天中贴正文。'
 q.get_by_role('textbox',name='Describe what you want to build, / commands, @ files or sessions').fill(prompt)
 q.get_by_role('button',name='Send message',exact=True).click()
 for i in range(180):
  q.wait_for_timeout(1000)
  if i>8 and q.get_by_role('button',name='Send message',exact=True).count():break
 text=q.locator('body').inner_text()
 (O/'real-first.txt').write_text(text)
 q.screenshot(path=str(O/'real-first.png'))
 print(text[-6000:])
 b.close()
