import subprocess,re,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path('plugins/dsh-reading/ux-live-bookmark-result.json')
for attempt in range(10):
 log=subprocess.check_output(['ssh','pc-gpu','wsl.exe','-u','root','--','head','-c','50000','/var/log/ka-dsh-web.log']).decode()
 if 'token=' in log:break
 time.sleep(1)
token=log.split('token=')[1].split()[0]
results=[];jobs=[];errors=[]
with sync_playwright() as p:
 b=p.chromium.launch();page=b.new_page(viewport={'width':1500,'height':950})
 page.on('pageerror',lambda e:errors.append(str(e)))
 def response(r):
  if '/ka-reading' in r.url and r.request.method=='POST':
   try:
    req=r.request.post_data_json
    if req['action']=='poll':
     v=r.json()
     if v.get('id'):jobs.append({'args':v['args'],'turn':v.get('turn')})
    elif req['action']=='ack':
     v=req.get('result',{});jobs.append({'result':{k:v[k] for k in ['error','path','pages','total'] if k in v},'images':len(v.get('images',[])),'textLengths':[len(x.get('text','')) for x in v.get('texts',[])]})
   except:pass
 page.on('response',response)
 page.goto('http://127.0.0.1:18958/?token='+token);page.wait_for_timeout(2500)
 # Fresh ordinary conversation, no historical user material.
 page.get_by_role('button',name='新建会话',exact=True).last.click();page.wait_for_timeout(700)
 for prompt in ['打开 reading-demo.pdf，翻到第二页，保存书签叫阅读体验复验1619。','打开 reading-demo.pdf，列出书签，然后打开阅读体验复验1619。','删除书签阅读体验复验1619，然后列出书签确认。']:
  if len(results)==1:
   page.get_by_role('button',name='新建会话',exact=True).last.click();page.wait_for_timeout(700)
  before=len(jobs)
  editor=page.get_by_role('textbox',name=re.compile('描述你想要构建'))
  if not editor.count():editor=page.locator('[contenteditable=true]').last
  editor.fill(prompt);page.get_by_role('button',name='发送消息',exact=True).click()
  start=time.time();page.wait_for_timeout(1500)
  while time.time()-start<200:
   page.wait_for_timeout(1000)
   if page.get_by_role('button',name='发送消息',exact=True).count() and page.get_by_role('button',name='发送消息',exact=True).is_visible():
    if time.time()-start>4:break
  body=page.locator('body').inner_text()
  result={'prompt':prompt,'visiblePage':page.get_by_role('spinbutton',name='页码').input_value() if page.get_by_role('spinbutton',name='页码').count() else None,'seconds':round(time.time()-start,1),'jobs':jobs[before:],'body':body[-16000:]}
  results.append(result);out.write_text(json.dumps({'results':results,'errors':errors},ensure_ascii=False,indent=2),encoding='utf8')
  print(prompt,result["visiblePage"],jobs[before:],flush=True)
 page.screenshot(path='plugins/dsh-reading/ux-live-bookmark-preview.png');b.close()

