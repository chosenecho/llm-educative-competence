import sys,json
from pathlib import Path
from playwright.sync_api import sync_playwright
n=sys.argv[1];base=Path('/opt/ka-dsh-lab/home/lab/series-isolated')/n;out=Path('/mnt/d/Compute/ka-review-20261217/evidence/isolated')/n
with sync_playwright() as p:
 b=p.chromium.launch();q=b.new_page(viewport={'width':1440,'height':900});t=(base/'logs/web.log').read_text().split('18970/?token=')[-1].split()[0];q.goto('http://127.0.0.1:18970/?token='+t,wait_until='networkidle');q.wait_for_timeout(600)
 if q.get_by_text('Continue',exact=True).count():q.get_by_text('Continue',exact=True).click();q.wait_for_timeout(400)
 q.get_by_text('New Session',exact=True).last.click();q.wait_for_timeout(500);q.get_by_role('button',name='Open right sidebar',exact=True).click();q.get_by_text({'writing':'写作','drawing':'绘画'}[n],exact=True).last.click();q.wait_for_timeout(500)
 if n=='writing':
  q.get_by_role('textbox',name='文稿路径').fill('acceptance.md');q.get_by_role('button',name='打开文稿',exact=True).click();q.get_by_role('textbox',name='写作正文').wait_for()
 def popup():
  if n=='drawing':q.get_by_role('button',name='文件操作',exact=True).click();q.get_by_role('group',name='文件菜单').wait_for()
  else:
   ed=q.get_by_role('textbox',name='写作正文');ed.click();ed.press('Control+Home');ed.press('Control+Shift+End');q.get_by_role('button',name='引用文本',exact=True).wait_for()
 for theme in ['Light','Dark','Light']:
  q.get_by_role('button',name='Account menu',exact=True).click();q.get_by_text('Settings',exact=True).last.click();q.get_by_text('General',exact=True).last.click();q.get_by_text(theme,exact=True).click();q.get_by_role('button',name='Close',exact=True).last.click();q.wait_for_timeout(300);popup();q.screenshot(path=str(out/(theme+'-popup.png')))
  if n=='drawing':
   style=q.get_by_role('group',name='文件菜单').evaluate('e=>({bg:getComputedStyle(e).backgroundColor,color:getComputedStyle(e).color})');print(theme,style);q.keyboard.press('Escape')
   rgb=q.locator('.dd-empty').evaluate('e=>getComputedStyle(e).color')
   import re
   channels=[int(v)/255 for v in re.findall(r'\d+',rgb)[:3]]
   linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in channels]
   luminance=sum(a*b for a,b in zip(linear,[.2126,.7152,.0722]))
   assert 1.05/(luminance+.05)>=4.5,(rgb,'insufficient contrast on white canvas')
   expected=('rgb(44, 44, 46)','rgb(249, 250, 251)') if theme=='Dark' else ('rgb(255, 255, 255)','rgb(15, 17, 21)')
   assert (style['bg'],style['color'])==expected,style
 print(n,'popup theme PASS');b.close()

