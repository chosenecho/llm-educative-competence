import sys,json
from pathlib import Path
from playwright.sync_api import sync_playwright
n=sys.argv[1];base=Path('/opt/ka-dsh-lab/home/lab/series-isolated')/n
with sync_playwright() as p:
 b=p.chromium.launch();q=b.new_page(viewport={'width':1440,'height':900});t=(base/'logs/web.log').read_text().split('18970/?token=')[-1].split()[0];q.goto('http://127.0.0.1:18970/?token='+t,wait_until='networkidle');q.wait_for_timeout(800)
 if q.get_by_text('Continue',exact=True).count():q.get_by_text('Continue',exact=True).click();q.wait_for_timeout(500)
 q.get_by_text('New Session',exact=True).last.click();q.wait_for_timeout(700)
 if n=='explore-together':
  q.get_by_role('button',name='Account menu',exact=True).click();q.get_by_text('Settings',exact=True).last.click();q.get_by_text('一起探索 · Explore Together',exact=True).click();q.wait_for_timeout(700)
  q.get_by_placeholder('输入代号').fill('合成隔离档案');q.get_by_role('button',name='新建档案',exact=True).click();q.wait_for_timeout(700)
  if q.get_by_role('button',name='关闭记忆',exact=True).count():q.get_by_role('button',name='关闭记忆',exact=True).click();q.wait_for_timeout(500)
  assert '个人记忆已关闭' in q.locator('body').inner_text()
  q.get_by_role('button',name='开启记忆',exact=True).click();q.wait_for_timeout(500);assert '个人记忆已开启' in q.locator('body').inner_text()
 else:
  q.get_by_role('button',name='Open right sidebar',exact=True).click();q.get_by_text({'writing':'写作','drawing':'绘画'}[n],exact=True).last.click();q.wait_for_timeout(600)
  if n=='writing':
   file=base/'home/acceptance.md';old=file.read_text();q.get_by_role('textbox',name='文稿路径').fill('acceptance.md');q.get_by_role('button',name='新建文稿',exact=True).click();q.wait_for_timeout(500);assert file.read_text()==old
   q.get_by_role('button',name='打开文稿',exact=True).click();editor=q.get_by_role('textbox',name='写作正文');editor.wait_for();assert editor.inner_text()==old
   editor.fill('待保存手稿');file.write_text('外部更新，不能覆盖');q.wait_for_timeout(1500);assert file.read_text()=='外部更新，不能覆盖'
   assert '未覆盖' in q.locator('body').inner_text() or '版本' in q.locator('body').inner_text()
  else:
   file=next((base/'home').glob('*.svg'));old=file.read_bytes()
   q.get_by_role('button',name='文件操作',exact=True).click();q.get_by_role('button',name='打开作品',exact=True).click();q.get_by_role('textbox',name='打开作品',exact=True).fill(file.name);q.get_by_role('button',name='确定',exact=True).click();q.wait_for_timeout(1000)
   assert q.get_by_role('img',name='绘画画布').locator('[data-id]').count()>0
   assert file.read_bytes()==old
 q.screenshot(path='/mnt/d/Compute/ka-review-20261217/evidence/isolated/'+n+'/interaction.png');print(n,'interaction PASS');b.close()
