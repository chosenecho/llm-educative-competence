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
 def save(): (base/'ui-reference-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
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
 jump=rd.get_by_role('textbox',name='页码',exact=True);jump.fill('99');jump.press('Enter');assert '请输入' in rd.inner_text();jump.fill('3');jump.press('Enter');page.wait_for_timeout(700)
 rd.get_by_role('button',name='引用当前页',exact=True).click();page.wait_for_timeout(300)
 assert '第 3 页' in page.locator('[contenteditable=true]').last.inner_text()
 rd.get_by_role('button',name='上一页',exact=True).click();page.wait_for_timeout(500)
 send('翻译我引用的这一页，注明文件页序。',quoted=True)
 assert '给读者的问题' in result['turns'][-1]['body']
 assert any(c.get('pages')==[3] or c.get('page')==3 for c in result['calls'] if c['action']=='pages'), 'Model did not read referenced page 3'
 result['checks'].append('page reference frozen at page 3 while view moved to page 2')
 page.screenshot(path=str(base/'ui-reading.png'))
 jump.fill('2');jump.press('Enter');page.wait_for_timeout(500)
 rd.get_by_role('combobox',name='页面缩放').select_option('page');page.wait_for_timeout(500)
 result['checks'].append('whole page zoom')
 result['themeControls']=page.get_by_role('button').all_text_contents()
 result['readerMetrics']=rd.evaluate('(e)=>({width:e.clientWidth,scrollWidth:e.scrollWidth,color:getComputedStyle(e).color,bg:getComputedStyle(e).backgroundColor})')
 page.emulate_media(color_scheme='dark');page.wait_for_timeout(600)
 result['darkMetrics']=rd.evaluate('(e)=>({bg:getComputedStyle(e).backgroundColor,fg:getComputedStyle(e).color})')
 page.screenshot(path=str(base/'ui-dark.png'))
 page.emulate_media(color_scheme='light');page.wait_for_timeout(500)
 assert rd.get_by_role('textbox',name='页码',exact=True).input_value()=='2'
 page.set_viewport_size({'width':1150,'height':900});page.wait_for_timeout(700)
 rd.get_by_role('button',name='搜索',exact=True).click()
 rd.get_by_role('textbox',name='搜索关键词').fill('zznonexistentzz')
 rd.get_by_role('button',name='查找',exact=True).click();page.wait_for_timeout(600)
 assert '没有匹配结果' in rd.inner_text()
 result['narrowMetrics']=rd.evaluate('(e)=>({width:e.clientWidth,scrollWidth:e.scrollWidth,side:getComputedStyle(e.querySelector(".rd-side")).position})')
 assert result['narrowMetrics']['scrollWidth']==result['narrowMetrics']['width']
 page.screenshot(path=str(base/'ui-narrow.png'))
 rd.get_by_role('button',name='关闭面板',exact=True).focus();page.keyboard.press('Escape')
 assert rd.get_by_role('button',name='搜索',exact=True).evaluate('(e)=>e===document.activeElement')
 result['checks']+=['system dark/light without reload preserves page','narrow layout and empty search','Escape restores focus']
 save();browser.close()
print(json.dumps({'checks':result['checks'],'errors':result['errors'],'calls':result['calls']},ensure_ascii=False))
