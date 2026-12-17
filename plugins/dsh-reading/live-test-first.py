import subprocess,re,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path('plugins/dsh-reading/live-result.json')
log=subprocess.check_output(['ssh','pc-gpu','wsl.exe','-u','root','--','head','-c','50000','/var/log/ka-dsh-web.log']).decode()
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
     v=req.get('result',{});jobs.append({'result':{k:v[k] for k in ['error','path','pages','total'] if k in v},'images':len(v.get('images',[]))})
   except:pass
 page.on('response',response)
 page.goto('http://127.0.0.1:18958/?token='+token);page.wait_for_timeout(2500)
 # Fresh ordinary conversation, no historical user material.
 page.get_by_role('button',name='新建会话',exact=True).last.click();page.wait_for_timeout(700)
 for prompt in ['打开 reading-demo.pdf，然后翻译第一页。','翻到第二页，把这一页和上一页连起来翻译，注意跨页句子。','请根据原文导读这两页，说明桥和渡口的变化表达了什么，引用两处原文并标明文件页序。']:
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
  result={'prompt':prompt,'seconds':round(time.time()-start,1),'jobs':jobs[before:],'body':body[-16000:]}
  results.append(result);out.write_text(json.dumps({'results':results,'errors':errors},ensure_ascii=False,indent=2),encoding='utf8')
  print(json.dumps(result,ensure_ascii=False),flush=True)
 page.screenshot(path='plugins/dsh-reading/live-preview.png');b.close()
