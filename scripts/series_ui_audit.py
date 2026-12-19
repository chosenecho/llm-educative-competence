"""Compute-only UI inspection. No writes to plugin data or model requests."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
O=Path('/mnt/d/Compute/ka-review-20261217/evidence/ui-audit');O.mkdir(exist_ok=True)
token=Path('/var/log/ka-dsh-web.log').read_text().split('18958/?token=')[-1].split()[0]
records=[]
with sync_playwright() as p:
 b=p.chromium.launch();q=b.new_page(viewport={'width':1440,'height':900});errors=[]
 q.on('pageerror',lambda e:errors.append(str(e)))
 q.goto('http://127.0.0.1:18958/?token='+token,wait_until='networkidle')
 if q.get_by_text('Continue',exact=True).count():q.get_by_text('Continue',exact=True).click()
 q.get_by_text('New Session',exact=True).last.click();q.wait_for_timeout(700)
 def snap(label,selector):
  q.wait_for_timeout(250);q.screenshot(path=str(O/(label+'.png')))
  el=q.locator(selector).last
  records.append({'label':label,'items':el.evaluate('''e=>[e,...e.querySelectorAll('button,input,textarea,select,h2,h3')].filter(x=>x.getClientRects().length).map(x=>{let s=getComputedStyle(x),r=x.getBoundingClientRect();return {tag:x.tagName,label:x.getAttribute('aria-label')||x.innerText?.slice(0,70),color:s.color,bg:s.backgroundColor,border:s.borderColor,radius:s.borderRadius,shadow:s.boxShadow,font:s.fontFamily,size:s.fontSize,height:r.height,x:r.x,y:r.y,width:r.width,role:x.getAttribute('role'),pressed:x.getAttribute('aria-pressed'),checked:x.getAttribute('aria-checked')}})''')})
 def settings():
  q.get_by_role('button',name='Account menu',exact=True).click();q.get_by_text('Settings',exact=True).last.click();q.wait_for_timeout(400)
 def theme(t):
  q.get_by_text('General',exact=True).last.click();q.get_by_text(t,exact=True).click();q.wait_for_timeout(200)
 settings()
 for t in ['Dark','Light']:
  theme(t);snap('host-settings-'+t,'[role=dialog]')
  q.get_by_text('一起探索 · Explore Together',exact=True).click();snap('explore-'+t,'[role=dialog]')
  q.set_viewport_size({'width':768,'height':900});snap('explore-narrow-'+t,'[role=dialog]');q.set_viewport_size({'width':1440,'height':900})
 q.get_by_role('button',name='Close',exact=True).last.click()
 q.get_by_role('button',name='Open right sidebar',exact=True).click()
 q.locator('[data-sidebar-right-guide-entry="drawing"]').click();q.wait_for_timeout(400)
 for t in ['Dark','Light']:
  settings();theme(t);q.get_by_role('button',name='Close',exact=True).last.click()
  q.get_by_role('button',name='文件操作',exact=True).click();snap('drawing-menu-'+t,'.dd-pop')
  q.get_by_role('button',name='打开作品',exact=True).click();snap('drawing-dialog-'+t,'.dd-dialog')
  q.keyboard.press('Escape')
 q.get_by_role('button',name='文件操作',exact=True).click()
 q.keyboard.press('ArrowDown')
 records.append({'label':'drawing-menu-arrow','focus':q.evaluate('document.activeElement?.textContent')})
 q.mouse.click(850,60);records.append({'label':'drawing-menu-outside','stillOpen':q.locator('.dd-pop').count()})
 q.keyboard.press('Escape')
 # Switch through the host tab chooser without editing any existing work.
 q.get_by_role('button',name='New tab',exact=True).click() if q.get_by_role('button',name='New tab',exact=True).count() else None
 q.get_by_text('阅读',exact=True).last.click();q.wait_for_timeout(400)
 q.get_by_role('button',name='选择 PDF',exact=True).click();q.get_by_role('textbox',name='PDF 路径').fill('reading-demo.pdf');q.get_by_role('button',name='打开 PDF',exact=True).click()
 q.get_by_role('img',name='PDF 第 1 页',exact=True).wait_for()
 for t in ['Dark','Light']:
  settings();theme(t);q.get_by_role('button',name='Close',exact=True).last.click()
  q.get_by_role('button',name='引用选项',exact=True).click();snap('reading-quote-'+t,'.rd-menu')
  records.append({'label':'reading-variables-'+t,'vars':q.locator('.rd').evaluate('''e=>Object.fromEntries(['--dsw-alias-label-link','--dsw-alias-label-error','--dsw-alias-bg-mask','--dsw-alias-shadow-popup','--dsw-elevation-panel','--dsw-alias-state-error-primary','--dsw-alias-link'].map(v=>[v,getComputedStyle(e).getPropertyValue(v)]))''')})
  q.keyboard.press('Escape')
  q.get_by_role('button',name='书签',exact=True).click();q.get_by_role('button',name='新增书签',exact=True).click();snap('reading-bookmark-'+t,'.rd-side')
  q.get_by_role('button',name='关闭面板',exact=True).click()
  q.get_by_role('textbox',name='页码',exact=True).fill('999999');q.get_by_role('textbox',name='页码',exact=True).press('Enter');snap('reading-error-'+t,'.rd-foot')
  q.get_by_role('button',name='清除提示',exact=True).click()
 q.set_viewport_size({'width':768,'height':900});q.get_by_role('button',name='更多操作',exact=True).click();snap('reading-more-narrow','.rd-menu')
 q.keyboard.press('Escape');q.set_viewport_size({'width':1440,'height':900})
 q.get_by_role('button',name='New tab',exact=True).click();q.get_by_text('写作',exact=True).last.click();q.wait_for_timeout(400)
 q.get_by_role('textbox',name='文稿路径').fill('ui-audit-file-does-not-exist.md');q.get_by_role('button',name='打开文稿',exact=True).click();q.wait_for_timeout(500);snap('writing-error','.kw-pane')
 q.get_by_role('button',name='New tab',exact=True).click();q.get_by_text('绘画',exact=True).last.click();q.wait_for_timeout(300)
 q.set_viewport_size({'width':768,'height':900});q.get_by_role('button',name='文件操作',exact=True).click();snap('drawing-menu-narrow','.dd-pop')
 q.get_by_role('button',name='打开作品',exact=True).click();snap('drawing-dialog-narrow','.dd-dialog');q.keyboard.press('Escape')
 q.set_viewport_size({'width':1440,'height':900});settings();q.get_by_text('一起探索 · Explore Together',exact=True).click()
 q.route('**/explore-together/settings',lambda r:r.fulfill(status=503,content_type='application/json',body='{}'))
 # Reload only this section. No profile or memory writes are submitted.
 q.get_by_text('General',exact=True).last.click();q.get_by_text('一起探索 · Explore Together',exact=True).click();q.wait_for_timeout(400);snap('explore-error','[role=dialog]')
 q.unroute('**/explore-together/settings')
 (O/'partial.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
 print('partial',len(records),'errors',errors,flush=True)
 print(q.locator('body').inner_text()[-1800:])
 b.close()
