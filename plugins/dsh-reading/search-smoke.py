import re,subprocess,json
from playwright.sync_api import sync_playwright
log=subprocess.check_output(['ssh','pc-gpu','wsl.exe','-u','root','--','head','-c','50000','/var/log/ka-dsh-web.log']).decode()
token=log.split('token=')[1].split()[0]
with sync_playwright() as p:
 b=p.chromium.launch();page=b.new_page(viewport={'width':1500,'height':950});errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto('http://127.0.0.1:18958/?token='+token);page.wait_for_timeout(3000)
 page.get_by_role('button',name='新建会话',exact=True).last.click();page.wait_for_timeout(800)
 editor=page.get_by_role('textbox',name=re.compile('描述你想要构建'))
 if not editor.count():editor=page.locator('[contenteditable=true]').last
 editor.fill('打开 reading-demo.pdf。');page.get_by_role('button',name='发送消息',exact=True).click()
 page.get_by_role('spinbutton',name='页码').wait_for(timeout=120000)
 page.wait_for_timeout(2000)
 page.get_by_role('spinbutton',name='页码').wait_for();page.wait_for_timeout(2000)
 page.get_by_role('button',name='下一页',exact=True).click();page.wait_for_timeout(600)
 assert page.get_by_role('spinbutton',name='页码').input_value()=='2'
 page.get_by_role('button',name='加书签',exact=True).click();page.wait_for_timeout(700)
 page.get_by_role('button',name='书签',exact=True).click();page.wait_for_timeout(700)
 page.get_by_role('button',name='上一页',exact=True).click();page.wait_for_timeout(400)
 page.get_by_role('button',name='第 2 页 · 第 2 页',exact=True).click();page.wait_for_timeout(1200)
 assert page.get_by_role('spinbutton',name='页码').input_value()=='2'
 page.get_by_role('button',name='书签',exact=True).click();page.wait_for_timeout(500)
 page.get_by_role('button',name='删除',exact=True).click();page.wait_for_timeout(500)
 captured=[];injected=[False]
 def route(r):
  data=r.request.post_data_json
  if data['action']=='poll' and not injected[0]:
   injected[0]=True;r.fulfill(json={'id':'smoke','args':{'action':'find','query':'changed meet'},'turn':{'path':'reading-demo.pdf','page':2}})
  elif data['action']=='ack' and data.get('id')=='smoke':
   captured.append(data['result']);r.fulfill(json={'ok':True})
  else:r.continue_()
 page.route('**/ka-reading',route)
 for i in range(100):
  page.wait_for_timeout(100)
  if captured:break
 assert captured, 'no page capture returned'
 result=captured[0];assert result['candidates'][0]['page']==2,str(result)[:300]
 page.screenshot(path='plugins/dsh-reading/search-smoke-preview.png')
 assert not errors,errors
 print(json.dumps({'render':True,'manualBookmarks':True,'find':result,'javascriptErrors':errors}))
 b.close()

