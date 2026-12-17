"""Visual acceptance on the compute worker, with an optional deployed target."""
import sys,json
from pathlib import Path
from playwright.sync_api import sync_playwright
name=sys.argv[1]
live='--live' in sys.argv
port=18958 if live else 18970
root=Path('/opt/ka-dsh-lab/home/lab/series-isolated')/name
log=Path('/var/log/ka-dsh-web.log') if live else root/'logs/web.log'
token=log.read_text().split(str(port)+'/?token=')[-1].split()[0]
out=Path('/mnt/d/Compute/ka-review-20261217/evidence/ui-alignment')/('deployed' if live else 'isolated')/name
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch();page=b.new_page(viewport={'width':1440,'height':900});errors=[];rows=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto('http://127.0.0.1:'+str(port)+'/?token='+token,wait_until='networkidle')
 if page.get_by_text('Continue',exact=True).count():page.get_by_text('Continue',exact=True).click()
 page.get_by_text('New Session',exact=True).last.click();page.wait_for_timeout(1000)
 page.get_by_role('button',name='Open right sidebar',exact=True).click()
 page.locator('[data-sidebar-right-guide-entry="'+name+'"]').click();page.wait_for_timeout(700)
 scope=page.locator({'writing':'.kw-pane','reading':'.rd','drawing':'.dsh-drawing'}[name])
 for theme in ['Dark','Light']:
  page.get_by_role('button',name='Account menu',exact=True).click();page.get_by_text('Settings',exact=True).last.click()
  page.get_by_text('General',exact=True).last.click();page.get_by_text(theme,exact=True).click()
  page.get_by_role('button',name='Close',exact=True).last.click();page.wait_for_timeout(500)
  for width in [1440,768]:
   page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(400)
   scope.wait_for(state='visible')
   info=scope.evaluate('''e=>({width:e.clientWidth,scroll:e.scrollWidth,bg:getComputedStyle(e).backgroundColor,buttons:[...e.querySelectorAll('button')].filter(b=>b.offsetWidth).map(b=>({label:b.getAttribute('aria-label')||b.textContent,bg:getComputedStyle(b).backgroundColor,color:getComputedStyle(b).color,radius:getComputedStyle(b).borderRadius}))})''')
   assert info['scroll']<=info['width']+1,info
   rows.append({'theme':theme,'viewport':width,**info})
   page.screenshot(path=str(out/(theme+'-'+str(width)+'.png')))
  page.set_viewport_size({'width':1440,'height':900})
 if name=='writing':
  field=page.get_by_role('textbox',name='文稿路径');field.fill('ui-alignment-missing-'+str(__import__('time').time_ns())+'.md')
  page.get_by_role('button',name='打开文稿',exact=True).click();page.wait_for_timeout(700)
  assert field.is_visible()
  assert scope.get_by_role('status').inner_text()
 elif name=='reading':
  page.get_by_role('button',name='选择 PDF',exact=True).click();field=page.get_by_role('textbox',name='PDF 路径');field.fill('ui-alignment-missing.pdf')
  page.get_by_role('button',name='打开 PDF',exact=True).click();page.wait_for_timeout(800)
  assert field.is_visible()
 elif name=='drawing':
  page.get_by_role('button',name='文件操作',exact=True).click();page.get_by_role('button',name='打开作品',exact=True).click()
  page.get_by_role('textbox',name='打开作品',exact=True).fill('ui-alignment-missing.svg')
 page.screenshot(path=str(out/'interaction.png'))
 assert not errors,errors
 (out/'result.json').write_text(json.dumps({'pass':True,'pageErrors':errors,'states':rows},ensure_ascii=False,indent=2))
 print(name,'deployed' if live else 'isolated','visual PASS')
 b.close()
