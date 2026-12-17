import subprocess,time,json,re
from pathlib import Path
from playwright.sync_api import sync_playwright
base=Path('plugins/dsh-reading')
log=subprocess.check_output(['ssh','pc-gpu','wsl.exe','-u','root','--','head','-c','50000','/var/log/ka-dsh-web.log']).decode()
token=log.split('token=')[1].split()[0]
result={'errors':[],'calls':[],'checks':[]}
with sync_playwright() as p:
 browser=p.chromium.launch();page=browser.new_page(viewport={'width':1550,'height':1000})
 page.on('pageerror',lambda e:result['errors'].append(str(e)))
 def response(r):
  if '/ka-reading' in r.url and r.request.method=='POST':
   try:
    req=r.request.post_data_json
    if req['action']=='poll':
     value=r.json()
     if value.get('id'):result['calls'].append(value['args'])
   except:pass
 page.on('response',response)
 def save(): (base/'ui-bookmark-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
 def send(prompt,quoted=False):
  editor=page.get_by_role('textbox',name=re.compile('描述你想要构建'))
  if not editor.count():editor=page.locator('[contenteditable=true]').last
  editor.click()
  if quoted:page.keyboard.insert_text(prompt)
  else:editor.fill(prompt)
  page.get_by_role('button',name='发送消息',exact=True).click();page.wait_for_timeout(2000)
  for _ in range(150):
   page.wait_for_timeout(1000)
   if page.get_by_role('button',name='发送消息',exact=True).is_visible():break
  page.wait_for_timeout(700)
  result.setdefault('turns',[]).append({'prompt':prompt,'body':page.locator('body').inner_text()[-14000:]});save()
 page.goto('http://127.0.0.1:18958/?token='+token);page.wait_for_timeout(2500)
 page.get_by_role('button',name='新建会话',exact=True).last.click();page.wait_for_timeout(700)
 page.get_by_role('button',name='打开右侧边栏',exact=True).click();page.wait_for_timeout(400)
 page.get_by_role('button',name='阅读',exact=True).click();page.wait_for_timeout(400)
 rd=page.get_by_role('region',name='PDF 阅读器')
 rd.get_by_role('button',name='更多操作',exact=True).click();rd.get_by_role('button',name='打开文件',exact=True).click()
 rd.get_by_role('textbox',name='PDF 路径').fill('reading-demo.pdf');rd.get_by_role('button',name='打开 PDF',exact=True).click();page.wait_for_timeout(1200)

 rd.get_by_role('button',name='书签',exact=True).click();rd.get_by_role('button',name='新增书签').click()
 title='验证-'+str(int(time.time()))
 rd.get_by_role('textbox',name='书签标题').fill(title);rd.get_by_role('textbox',name='书签备注').fill('独立测试');rd.get_by_role('button',name='保存书签',exact=True).click();page.wait_for_timeout(500)
 def item(t):return rd.locator('article').filter(has_text=t+' · 第 1 页')
 item(title).get_by_role('button',name='书签更多操作').click();rd.get_by_role('button',name='编辑',exact=True).click()
 rd.get_by_role('textbox',name='书签标题').fill(title+'改');rd.get_by_role('button',name='保存书签',exact=True).click();page.wait_for_timeout(500)
 assert item(title+'改').count()==1
 item(title+'改').get_by_role('button',name='书签更多操作').click();rd.get_by_role('button',name='删除',exact=True).click();page.wait_for_timeout(400)
 assert item(title+'改').count()==0
 rd.get_by_role('button',name='撤销删除',exact=True).click();page.wait_for_timeout(500);assert item(title+'改').count()==1
 page.screenshot(path=str(base/'ui-bookmarks.png'))
 item(title+'改').get_by_role('button',name='书签更多操作').click();rd.get_by_role('button',name='删除',exact=True).click();page.wait_for_timeout(400);assert item(title+'改').count()==0
 result['checks']=['bookmark create edit delete undo and cleanup'];save();browser.close()
print(json.dumps(result,ensure_ascii=False))
