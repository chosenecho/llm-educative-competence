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
 def save(): (base/'current-page-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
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

 jump=rd.get_by_role('textbox',name='页码',exact=True)
 send('翻译这一页，注明文件页序。')
 assert any(c.get('page')==1 or c.get('pages')==[1] or c['action']=='pages' and not any(k in c for k in ['page','pages','relative']) for c in result['calls'])
 start=len(result['calls']);jump.fill('3');jump.press('Enter');page.wait_for_timeout(700)
 send('翻译这一页，注明文件页序。')
 current=result['calls'][start:];assert any(c['action']=='pages' and (c.get('page')==3 or c.get('pages')==[3] or not any(k in c for k in ['page','pages','relative'])) for c in current), current
 assert '给读者的问题' in result['turns'][-1]['body']
 result['checks'].append('manual page 1 to 3 then implicit this-page reads page 3')
 start=len(result['calls']);jump.fill('2');jump.press('Enter');page.wait_for_timeout(500)
 send('翻译这一页和上一页，按文件页序标明。')
 current=result['calls'][start:];assert any(c['action']=='pages' for c in current)
 assert '桥' in result['turns'][-1]['body']
 result['checks'].append('manual page 2 and previous page translation')
 page.screenshot(path=str(base/'current-page-live.png'))
 rd.get_by_role('button',name='书签',exact=True).click();rd.get_by_role('button',name='新增书签').click()
 title='当前页验收-'+str(int(time.time()))+'-长标题测试覆盖书签侧栏布局'
 rd.get_by_role('textbox',name='书签标题').fill(title);rd.get_by_role('button',name='保存书签',exact=True).click();page.wait_for_timeout(500)
 item=rd.locator('article').filter(has_text=title)
 assert item.count()==1
 result['bookmarkMetrics']=item.evaluate('(e)=>({width:e.clientWidth,scroll:e.scrollWidth,action:e.querySelector("button[aria-label=书签更多操作]").getBoundingClientRect().width,label:getComputedStyle(e.querySelector("button[aria-label=书签更多操作] .rd-label")).display})')
 assert result['bookmarkMetrics']['scroll']<=result['bookmarkMetrics']['width']
 assert result['bookmarkMetrics']['label']=='none'
 page.screenshot(path=str(base/'bookmark-fixed.png'))
 page.set_viewport_size({'width':1150,'height':900});page.wait_for_timeout(600)
 assert item.evaluate('(e)=>e.scrollWidth<=e.clientWidth')
 item.get_by_role('button',name='书签更多操作').click();rd.get_by_role('button',name='删除',exact=True).click();page.wait_for_timeout(500)
 assert item.count()==0
 result['checks'].append('long bookmark title and fixed icon button fit wide and narrow sidebar')
 save();browser.close()
print(json.dumps({'checks':result['checks'],'errors':result['errors'],'calls':result['calls']},ensure_ascii=False))
