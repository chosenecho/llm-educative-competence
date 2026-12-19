"""Compute-worker browser regression for reviewed frontend states. Synthetic settings only."""
import sys,json
from pathlib import Path
from playwright.sync_api import sync_playwright
n=sys.argv[1];live='--live' in sys.argv
base=Path('/opt/ka-dsh-lab/home/lab/series-isolated')/n
out=Path('/mnt/d/Compute/ka-review-20261217/evidence/ui-fixes')/('live' if live else n);out.mkdir(parents=True,exist_ok=True)
port=18958 if live else 18970
log=Path('/var/log/ka-dsh-web.log') if live else base/'logs/web.log'
token=log.read_text().split(str(port)+'/?token=')[-1].split()[0]
with sync_playwright() as p:
 b=p.chromium.launch();q=b.new_page(viewport={'width':1440,'height':900});errors=[];q.on('pageerror',lambda e:errors.append(str(e)))
 q.goto('http://127.0.0.1:'+str(port)+'/?token='+token,wait_until='networkidle')
 if q.get_by_text('Continue',exact=True).count():q.get_by_text('Continue',exact=True).click()
 q.get_by_text('New Session',exact=True).last.click();q.wait_for_timeout(500)
 def settings():
  q.get_by_role('button',name='Account menu',exact=True).click();q.get_by_text('Settings',exact=True).last.click()
 def theme(t):
  settings();q.get_by_text('General',exact=True).last.click();q.get_by_text(t,exact=True).click();q.get_by_role('button',name='Close',exact=True).last.click()
 def snap(label):
  q.wait_for_timeout(400)
  if n=='explore-together' and label not in ('load-error',):q.get_by_role('textbox',name='档案代号').wait_for()
  q.screenshot(path=str(out/(n+'-'+label+'.png')))
 try:
  if n=='explore-together':
   sample={'profiles':[{'id':'synthetic','name':'合成验收档案 · 长名称显示与换行测试','since':1}],'current':{'id':'synthetic'},'profile':{'id':'synthetic','since':1},'notes':[{'id':'synthetic-note','topic':'合成数据','quote':'仅供界面验收，不是真实个人记忆。','time':0}]}
   calls=[];fail=[True]
   def route(r):
    a=r.request.post_data_json;calls.append(a)
    if fail[0]:r.fulfill(status=503,body='{}');return
    if a['action']=='delete':sample['notes']=[]
    if a['action'] in ('off','on'):
     sample['profile']['since']=1 if a['action']=='on' else None;sample['profiles'][0]['since']=sample['profile']['since']
    r.fulfill(content_type='application/json',body=json.dumps(sample))
   q.route('**/explore-together/settings',route);settings();q.get_by_text('一起探索 · Explore Together',exact=True).click();q.get_by_role('alert').filter(has_text='暂时无法加载').wait_for();snap('load-error')
   fail[0]=False;q.get_by_role('button',name='重试',exact=True).click();q.get_by_role('switch',name='个人记忆').wait_for()
   assert q.get_by_role('button',name='已设为默认').is_disabled()
   q.get_by_role('switch').click();q.wait_for_timeout(150);assert q.get_by_role('switch').get_attribute('aria-checked')=='false'
   q.get_by_role('switch').click();q.wait_for_timeout(150)
   q.get_by_role('textbox',name='档案代号').fill('保留输入');fail[0]=True;q.get_by_role('button',name='新建档案',exact=True).click();q.get_by_role('alert').filter(has_text='当前内容已保留').wait_for();assert q.get_by_role('textbox',name='档案代号').input_value()=='保留输入'
   fail[0]=False;q.get_by_role('button',name='重试',exact=True).click();q.wait_for_timeout(150);assert q.get_by_role('textbox',name='档案代号').input_value()==''
   q.get_by_role('button',name='删除',exact=True).click();assert not any(x['action']=='delete' for x in calls);snap('delete-confirm');q.get_by_role('button',name='取消',exact=True).click();assert not any(x['action']=='delete' for x in calls)
   q.get_by_role('button',name='删除',exact=True).click();q.get_by_role('button',name='确认删除',exact=True).click();q.get_by_text('暂无记忆',exact=True).wait_for()
   for t in ['Dark','Light']:
    q.get_by_text('General',exact=True).last.click();q.get_by_text(t,exact=True).click();q.get_by_text('一起探索 · Explore Together',exact=True).click();snap(t);q.set_viewport_size({'width':768,'height':900});snap(t+'-narrow');q.set_viewport_size({'width':1440,'height':900})
  else:
   q.get_by_role('button',name='Open right sidebar',exact=True).click();q.get_by_text({'writing':'写作','drawing':'绘画','reading':'阅读'}[n],exact=True).last.click();q.wait_for_timeout(400)
   if n=='writing':
    q.get_by_role('textbox',name='文稿路径').fill('ui-fixes-missing.md');q.get_by_role('button',name='打开文稿',exact=True).click();q.locator('.kw-pane [role=alert]').wait_for();assert q.get_by_role('textbox',name='文稿路径').get_attribute('aria-invalid')=='true'
   elif n=='drawing':
    q.get_by_role('button',name='文件操作',exact=True).click();q.get_by_role('menu',name='文件菜单').wait_for();q.keyboard.press('End');assert q.evaluate('document.activeElement.getAttribute("role")')=='menuitem';q.keyboard.press('Home');assert q.evaluate('document.activeElement.textContent')=='新建作品';q.keyboard.press('ArrowDown');assert q.evaluate('document.activeElement.textContent')=='打开作品';snap('menu-keyboard');q.locator('.dd-workspace').click(position={'x':20,'y':20});assert q.locator('.dd-pop').count()==0
    q.get_by_role('button',name='文件操作',exact=True).click();q.get_by_role('menuitem',name='打开作品',exact=True).click();q.get_by_role('textbox',name='打开作品').fill('ui-fixes-missing.svg');q.get_by_role('button',name='打开',exact=True).click();q.locator('.dd-dialog [role=alert]').wait_for();assert q.get_by_role('textbox',name='打开作品').input_value()=='ui-fixes-missing.svg';snap('dialog-error');q.keyboard.press('Escape');assert q.locator('.dd-dialog').count()==0
   else:
    q.get_by_role('button',name='选择 PDF',exact=True).click();q.get_by_role('textbox',name='PDF 路径').fill('reading-demo.pdf');q.get_by_role('button',name='打开 PDF',exact=True).click();q.get_by_role('img',name='PDF 第 1 页',exact=True).wait_for()
   for t in ['Dark','Light']:
    theme(t)
    if n=='drawing':q.get_by_role('button',name='文件操作',exact=True).click();q.get_by_role('menuitem',name='打开作品',exact=True).click()
    elif n=='reading':q.get_by_role('button',name='引用选项',exact=True).click()
    snap(t);q.set_viewport_size({'width':768,'height':900});snap(t+'-narrow');q.set_viewport_size({'width':1440,'height':900})
    if n!='writing':q.keyboard.press('Escape')
   if n=='reading':
    q.get_by_role('button',name='书签',exact=True).click();q.get_by_role('button',name='新增书签',exact=True).click();snap('bookmark-form')
    styles=q.locator('.rd-side input,.rd-side textarea').evaluate_all('es=>es.map(e=>({radius:getComputedStyle(e).borderRadius,bg:getComputedStyle(e).backgroundColor}))');assert len(styles)>=2 and all(x['radius']=='10px' for x in styles),styles
   if n=='drawing' and not live:
    canvas=q.get_by_role('img',name='绘画画布');box=canvas.bounding_box();q.mouse.move(box['x']+100,box['y']+100);q.mouse.down();q.mouse.move(box['x']+160,box['y']+130,steps=5);q.mouse.up();q.get_by_role('button',name='文件操作',exact=True).click();q.get_by_role('menuitem',name='新建作品',exact=True).click();q.get_by_role('alertdialog',name='放弃未保存的修改').wait_for();snap('discard-confirm');q.get_by_role('button',name='保留修改').click();assert canvas.locator('[data-id]').count()>0
  assert not errors,errors
  (out/(n+'-result.json')).write_text(json.dumps({'passed':True,'browserErrors':errors,'settingsData':'browser-stubbed synthetic only' if n=='explore-together' else None},ensure_ascii=False));print(n,'UI fixes PASS',flush=True)
 except:
  snap('failure');(out/(n+'-failure.txt')).write_text(q.locator('body').inner_text());raise
 finally:b.close()
