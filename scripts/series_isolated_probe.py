"""Remote-only single-plugin browser acceptance with synthetic files."""
import json,re,sys,time
from pathlib import Path
from playwright.sync_api import sync_playwright
name=sys.argv[1]
base=Path('/opt/ka-dsh-lab/home/lab/series-isolated')/name
out=Path('/mnt/d/Compute/ka-review-20261217/evidence/isolated')/name
out.mkdir(parents=True,exist_ok=True)
log=(base/'logs/web.log').read_text()
token=log.split('18970/?token=')[-1].split()[0]
with sync_playwright() as p:
 b=p.chromium.launch();page=b.new_page(viewport={'width':1440,'height':900});errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 try:
  page.goto('http://127.0.0.1:18970/?token='+token,wait_until='networkidle');page.wait_for_timeout(1000)
  if page.get_by_text('Continue',exact=True).count(): page.get_by_text('Continue',exact=True).click();page.wait_for_timeout(700)
  if page.get_by_text('Choose workspace',exact=True).count():
   page.get_by_text('Choose workspace',exact=True).click();page.wait_for_timeout(500);page.get_by_role('button',name='Open',exact=True).click();page.wait_for_timeout(700)
  page.get_by_text('New Session',exact=True).last.click();page.wait_for_timeout(1000)
  if name in ('writing','reading','drawing'):
   page.get_by_role('button',name='Open right sidebar',exact=True).click();page.wait_for_timeout(500)
   label={'writing':'写作','reading':'阅读','drawing':'绘画'}[name]
   for other in {'写作','阅读','绘画'}-{label}:
    assert page.get_by_role('button',name=other,exact=True).count()==0,'unexpected plugin '+other
   page.get_by_text(label,exact=True).last.click();page.wait_for_timeout(500)
  if name=='writing':
   page.get_by_role('textbox',name='文稿路径').fill('acceptance.md');page.get_by_role('button',name=('打开文稿' if (base/'home/acceptance.md').exists() else '新建文稿'),exact=True).click()
   editor=page.get_by_role('textbox',name='写作正文');editor.wait_for();editor.fill('合成验收文稿，保存与重装。');page.wait_for_timeout(2200)
   assert (base/'home/acceptance.md').read_text()=='合成验收文稿，保存与重装。'
  elif name=='reading':
   page.get_by_role('button',name='选择 PDF',exact=True).click();page.get_by_role('textbox',name='PDF 路径').fill('reading-demo.pdf');page.get_by_role('button',name='打开 PDF',exact=True).click()
   page.get_by_role('img',name='PDF 第 1 页',exact=True).wait_for();page.get_by_role('button',name='下一页',exact=True).click();page.get_by_role('img',name='PDF 第 2 页',exact=True).wait_for()
   page.get_by_role('button',name='搜索',exact=True).click();page.get_by_role('textbox',name='搜索关键词').fill('bridge');page.get_by_role('button',name='查找',exact=True).click();page.wait_for_timeout(3500)
   text=page.locator('body').inner_text();assert '匹配词 bridge' in text and '局部搜索' in text,text
   page.get_by_role('button',name='关闭面板',exact=True).click()
  elif name=='drawing':
   canvas=page.get_by_role('img',name='绘画画布');canvas.wait_for();box=canvas.bounding_box();page.mouse.move(box['x']+box['width']*.25,box['y']+box['height']*.25);page.mouse.down();page.mouse.move(box['x']+box['width']*.45,box['y']+box['height']*.35,steps=15);page.mouse.up();page.wait_for_timeout(2200)
   assert canvas.locator('[data-id]').count()>0
   assert list((base/'home').rglob('*.svg'))
  page.screenshot(path=str(out/'light.png'))
  for theme in ['Dark','Light']:
   page.get_by_role('button',name='Account menu',exact=True).click();page.get_by_text('Settings',exact=True).last.click();page.wait_for_timeout(500)
   page.get_by_text('General',exact=True).last.click();page.get_by_text(theme,exact=True).click()
   if name=='explore-together':page.get_by_text('一起探索 · Explore Together',exact=True).click();page.wait_for_timeout(500);assert '一起探索 · Explore Together' in page.locator('body').inner_text()
   page.screenshot(path=str(out/(theme+'-settings.png')))
   page.get_by_role('button',name='Close',exact=True).last.click();page.wait_for_timeout(500)
   page.screenshot(path=str(out/(theme+'.png')))
   if name=='writing':assert editor.inner_text()=='合成验收文稿，保存与重装。'
   if name=='drawing':assert canvas.locator('[data-id]').count()>0
  page.set_viewport_size({'width':768,'height':900});page.wait_for_timeout(500);page.screenshot(path=str(out/'narrow.png'))
  assert not errors,errors
  (out/'result.json').write_text(json.dumps({'status':'pass','errors':errors,'url':page.url.split('?')[0]},ensure_ascii=False))
  print(name,'PASS',len(errors),'browser errors')
 except Exception as e:
  (out/'failure.txt').write_text(str(e)+chr(10)+page.locator('body').inner_text());page.screenshot(path=str(out/'failure.png'));print(name,'FAIL',str(e)[:300]);raise
 finally:b.close()
