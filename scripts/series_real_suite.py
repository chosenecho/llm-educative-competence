import json,time,traceback
from pathlib import Path
from playwright.sync_api import sync_playwright
B=Path('/opt/ka-dsh-lab/home/lab/series-isolated/writing')
O=Path('/mnt/d/Compute/ka-review-20261217/evidence/dialogue/live');O.mkdir(parents=True,exist_ok=True)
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
  turn('01-create','请创建一篇三段短文，主题是雨后老街，文件名 live-dialogue-2.md，每段一句话，总共不超过120字。实际保存并在旁边展开供我编辑。')
  ed.wait_for();original=(B/'home/live-dialogue-2.md').read_text();assert len(original)>20
  turn('02-reveal','把刚才短文的第二段定位给我看看，只展示，不修改。')
  assert (B/'home/live-dialogue-2.md').read_text()==original
  turn('03-rewrite','请把第二段改成“桥边的灯亮了，行人收起伞慢慢回家。”，其他段落不变。')
  assert '桥边的灯亮了' in ed.inner_text()
  turn('04-undo','撤销刚才对文稿的那次修改。')
  assert (B/'home/live-dialogue-2.md').read_text()==original
  prompt='把这篇文章改成更朴素的三段文字，不超过120字。'
  submit(prompt);q.wait_for_timeout(500)
  ed.fill('人工标题\n人工正文\n人工结尾')
  finish('05-manual-during-model',prompt)
  assert ed.is_visible()
  turn('06-undo-manual','撤销刚才 AI 的文稿修改，恢复你执行改写前的手动文字。')
  assert ed.inner_text()=='人工标题\n人工正文\n人工结尾'
  turn('07-close','先收起写作文稿，保存好我的手动文字。')
  assert ed.is_hidden();assert (B/'home/live-dialogue-2.md').read_text()=='人工标题\n人工正文\n人工结尾'
  turn('08-reopen','重新打开 live-dialogue-2.md 给我看，不修改内容。')
  ed.wait_for();assert ed.inner_text()=='人工标题\n人工正文\n人工结尾'
  turn('09-reader','打开工作区 reading-demo.pdf 的第二页给我看，保留写作文稿。')
  q.get_by_role('img',name='PDF 第 2 页',exact=True).wait_for()
  turn('10-reader-find','在这份 PDF 中查找 bridge，把匹配页展示出来，不修改文件。')
  turn('11-reader-close','只收起阅读器，写作文稿保留。')
  assert q.get_by_role('img',name='PDF 第 2 页',exact=True).is_hidden()
  turn('12-draw','请在绘画画布上画一个蓝色圆形，保存为 live-circle-2.svg，并展开给我看。')
  canvas=q.get_by_role('img',name='绘画画布');canvas.wait_for();assert canvas.locator('[data-id]').count()>0
  assert (B/'home/live-circle-2.svg').exists()
  turn('13-draw-edit','把画布中的蓝色圆形改成红色，保存。')
  turn('14-draw-undo','撤销刚才绘画的颜色修改并保存。')
  box=canvas.bounding_box();q.mouse.move(box['x']+30,box['y']+30);q.mouse.down();q.mouse.move(box['x']+90,box['y']+70,steps=10);q.mouse.up();q.wait_for_timeout(1000)
  count=canvas.locator('[data-id]').count();assert count>=2
  turn('15-draw-close','保存我的手绘线条，然后只收起绘画视图，其他作品保留。')
  assert canvas.is_hidden()
  turn('16-draw-reopen','打开 live-circle-2.svg 给我看，不修改。')
  canvas.wait_for();assert canvas.locator('[data-id]').count()==count
  assert not errors,errors
  (O/'result.json').write_text(json.dumps({'pass':True,'errors':errors,'steps':len(steps),'model':'auto/deepseek-v4.1-flash','mocked':False}))
 except Exception as e:
  (O/'failure.txt').write_text(str(e)+'\n'+traceback.format_exc());q.screenshot(path=str(O/'failure.png'));raise
 finally:b.close()

