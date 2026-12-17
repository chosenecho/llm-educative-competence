"""Exercise all drawing dialog variants using synthetic files on the worker."""
from pathlib import Path
from playwright.sync_api import sync_playwright
base=Path('/opt/ka-dsh-lab/home/lab/series-isolated/drawing')
out=Path('/mnt/d/Compute/ka-review-20261217/evidence/ui-fixes/drawing')
t=(base/'logs/web.log').read_text().split('18970/?token=')[-1].split()[0]
with sync_playwright() as p:
 b=p.chromium.launch();q=b.new_page(viewport={'width':1440,'height':900});q.goto('http://127.0.0.1:18970/?token='+t,wait_until='networkidle')
 if q.get_by_text('Continue',exact=True).count():q.get_by_text('Continue',exact=True).click()
 q.get_by_text('New Session',exact=True).last.click();q.get_by_role('button',name='Open right sidebar',exact=True).click();q.get_by_text('绘画',exact=True).last.click()
 def file(label):q.get_by_role('button',name='文件操作',exact=True).click();q.get_by_role('menuitem',name=label,exact=True).click()
 def submit(title,value,label):
  q.get_by_role('textbox',name=title,exact=True).fill(value);q.get_by_role('button',name=label,exact=True).click();q.locator('.dd-dialog').wait_for(state='detached')
 file('另存为');submit('另存为','ui-dialog-save.svg','保存');assert (base/'home/ui-dialog-save.svg').exists()
 file('重命名作品');submit('重命名作品','ui-dialog-renamed.svg','重命名');assert (base/'home/ui-dialog-renamed.svg').exists()
 file('打开作品');q.get_by_role('textbox',name='打开作品').fill('missing-retry.svg');q.get_by_role('button',name='打开',exact=True).click();q.locator('.dd-dialog [role=alert]').wait_for();submit('打开作品','ui-dialog-renamed.svg','打开')
 q.get_by_role('button',name='文字',exact=True).click();canvas=q.get_by_role('img',name='绘画画布');canvas.click(position={'x':120,'y':150});q.get_by_role('dialog').wait_for();title=q.get_by_role('dialog').get_attribute('aria-label');submit(title,'合成文字验证','应用');assert canvas.locator('text').filter(has_text='合成文字验证').count()==1
 q.wait_for_timeout(1500);assert '合成文字验证' in (base/'home/ui-dialog-renamed.svg').read_text()
 q.screenshot(path=str(out/'all-dialogs-result.png'));print('drawing open/save-as/rename/text and retry PASS');b.close()
