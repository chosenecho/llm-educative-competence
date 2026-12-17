import re,subprocess,json
from playwright.sync_api import sync_playwright
log=subprocess.check_output(['ssh','pc-gpu','wsl.exe','-u','root','--','head','-c','50000','/var/log/ka-dsh-web.log']).decode()
token=log.split('token=')[1].split()[0]
with sync_playwright() as p:
 b=p.chromium.launch();page=b.new_page(viewport={'width':1500,'height':950});errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto('http://127.0.0.1:18958/?token='+token);page.wait_for_timeout(3000)
 page.get_by_role('button',name='打开右侧边栏',exact=True).click()
 page.get_by_role('button',name=re.compile('阅读.*PDF')).click()
 page.get_by_role('textbox',name='PDF 路径').fill('reading-demo.pdf');page.get_by_role('button',name='打开',exact=True).click()
 page.get_by_role('spinbutton',name='页码').wait_for();page.wait_for_timeout(2000)
 page.get_by_role('button',name='下一页',exact=True).click();page.wait_for_timeout(600)
 assert page.get_by_role('spinbutton',name='页码').input_value()=='2'
 captured=[];injected=[False]
 def route(r):
  data=r.request.post_data_json
  if data['action']=='poll' and not injected[0]:
   injected[0]=True;r.fulfill(json={'id':'smoke','args':{'action':'pages','pages':[1,2]},'turn':{'path':'reading-demo.pdf','page':2}})
  elif data['action']=='ack' and data.get('id')=='smoke':
   captured.append(data['result']);r.fulfill(json={'ok':True})
  else:r.continue_()
 page.route('**/ka-reading',route)
 for i in range(100):
  page.wait_for_timeout(100)
  if captured:break
 assert captured, 'no page capture returned'
 result=captured[0];assert result.get('pages')==[1,2],str(result)[:300]
 assert len(result['images'])==2 and all(len(x['data'])>5000 for x in result['images'])
 assert 'Before the bridge' in result['texts'][0]['text']
 assert 'every journey began' in result['texts'][1]['text']
 page.screenshot(path='plugins/dsh-reading/preview.png')
 assert not errors,errors
 print(json.dumps({'render':True,'nextPage':True,'twoPageImages':[len(x['data']) for x in result['images']],'crossPageText':True,'javascriptErrors':errors}))
 b.close()
