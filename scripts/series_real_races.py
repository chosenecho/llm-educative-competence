import json,time,traceback
from pathlib import Path
from playwright.sync_api import sync_playwright
B=Path('/opt/ka-dsh-lab/home/lab/series-isolated/writing')
O=Path('/mnt/d/Compute/ka-review-20261217/evidence/dialogue/races');O.mkdir(parents=True,exist_ok=True)
steps=[];errors=[];acks=[]
with sync_playwright() as p:
 b=p.chromium.launch();q=b.new_page(viewport={'width':1440,'height':900});q.set_default_timeout(20000)
 q.on('pageerror',lambda e:errors.append(str(e)))
 def observe(req):
  if req.method=='POST' and req.url.rsplit('/',1)[-1] in ['ka-writing','ka-reading','dsh-drawing']:
   a=req.post_data_json
   if a.get('action')=='ack':acks.append({'plugin':req.url.rsplit('/',1)[-1],'result':a.get('result')})
 q.on('request',observe)
 token=(B/'logs/web.log').read_text().split('18970/?token=')[-1].split()[0]
 q.goto('http://127.0.0.1:18970/?token='+token,wait_until='networkidle');q.wait_for_timeout(700)
 if q.get_by_text('Continue',exact=True).count():q.get_by_text('Continue',exact=True).click();q.wait_for_timeout(400)
 q.get_by_text('New Session',exact=True).last.click();q.wait_for_timeout(700)
 def submit(text):


  q.locator('[contenteditable=true][aria-label*="commands"]').filter(visible=True).first.fill(text);q.get_by_role('button',name='Send message',exact=True).click()
 def finish(label,prompt):
  for i in range(240):
   q.wait_for_timeout(1000)
   if 'This turn failed' in q.locator('body').inner_text():raise AssertionError('model transport failure '+label)
   if i>5 and q.get_by_role('button',name='Send message',exact=True).count():break
  else:raise AssertionError('model timeout '+label)
  steps.append({'step':label,'prompt':prompt,'acks':list(acks)})
  (O/(label+'.txt')).write_text(q.locator('body').inner_text());q.screenshot(path=str(O/(label+'.png')))
  (O/'steps.json').write_text(json.dumps(steps,ensure_ascii=False,indent=2));print(label,'completed',flush=True)
 def turn(label,text):submit(text);finish(label,text)
 ed=q.get_by_role('textbox',name='写作正文')
 try:
  import re
  home=B/'home'
  name='race-'+str(time.time_ns())
  path=home/(name+'.md')
  turn('01-open',f'请新建写作文稿 {path.name}，正文只写“河边有一棵树。”，保存并展开。')
  ed.wait_for(); original=path.read_text()
  print(q.get_by_text(path.name,exact=True).last.evaluate('e=>e.parentElement.parentElement.outerHTML.slice(0,1300)'),flush=True)
  prompt='请用写作编辑器将当前文稿改成一段春天的短文并保存。若文件被切换或关闭请停止。'
  submit(prompt);q.wait_for_timeout(500);q.get_by_role('button',name='另存副本').click()
  q.wait_for_timeout(500);ed.fill('用户独立副本')
  finish('02-switch',prompt)
  copy=next(home.glob(name+'-*.md'))
  print(path.read_text(),copy.read_text(),acks[-1],flush=True)
  assert path.read_text()==original and copy.read_text()=='用户独立副本'
  tab=q.get_by_text(copy.name,exact=True).last;tab.hover()
  print(tab.evaluate('e=>e.parentElement.parentElement.outerHTML.slice(0,1500)'),flush=True)
  prompt='请在当前写作文稿末尾添加一段风景描写。若文稿已关闭请停止。'
  submit(prompt);q.wait_for_timeout(500);tab.hover();tab.locator('..').locator('button').last.click(timeout=2500)
  finish('03-close',prompt)
  assert ed.is_hidden() and copy.read_text()=='用户独立副本' and path.read_text()==original
  assert not errors
  (O/'result.json').write_text(json.dumps(dict(success=True,errors=errors)))
 except Exception:
  q.screenshot(path=str(O/'error.png'));raise
 finally:b.close()

