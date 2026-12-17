import subprocess, time, json, re
from pathlib import Path
from playwright.sync_api import sync_playwright

base = Path('plugins/dsh-reading')
log = subprocess.check_output(['ssh','pc-gpu','wsl.exe','-u','root','--','tail','-c','50000','/var/log/ka-dsh-web.log']).decode()
token = log.split('token=')[-1].split()[0]
result = {'errors': [], 'calls': [], 'acks': []}
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={'width':1550,'height':1000})
    page.on('pageerror', lambda e: result['errors'].append(str(e)))
    def response(r):
        if '/ka-reading' not in r.url or r.request.method != 'POST': return
        try:
            req = r.request.post_data_json
            if req['action'] == 'poll':
                value = r.json()
                if value.get('id'): result['calls'].append(value['args'])
            if req['action'] == 'ack': result['acks'].append(req.get('result', {}))
        except Exception: pass
    page.on('response',response)
    page.goto('http://127.0.0.1:18958/?token='+token); page.wait_for_timeout(2500)
    page.get_by_role('button',name='新建会话',exact=True).last.click(); page.wait_for_timeout(700)
    page.get_by_role('button',name='打开右侧边栏',exact=True).click(); page.wait_for_timeout(400)
    page.get_by_role('button',name='阅读',exact=True).click(); page.wait_for_timeout(400)
    rd=page.get_by_role('region',name='PDF 阅读器')
    rd.get_by_role('button',name='更多操作',exact=True).click(); rd.get_by_role('button',name='打开文件',exact=True).click()
    rd.get_by_role('textbox',name='PDF 路径').fill('reading-longbook-demo.pdf'); rd.get_by_role('button',name='打开 PDF',exact=True).click(); page.wait_for_timeout(1500)
    editor=page.get_by_role('textbox',name=re.compile('描述你想要构建'))
    if not editor.count(): editor=page.locator('[contenteditable=true]').last
    editor.fill('帮我翻到书里面伊丽莎白参观达西庄园、对他逐渐改观的相关内容，并简要说明依据。')
    page.get_by_role('button',name='发送消息',exact=True).click(); start=time.time(); page.wait_for_timeout(2000)
    for _ in range(240):
        page.wait_for_timeout(1000)
        if page.get_by_role('button',name='发送消息',exact=True).is_visible() and time.time()-start>5: break
    result['seconds']=round(time.time()-start,1); result['body']=page.locator('body').inner_text()
    result['page']=rd.get_by_role('textbox',name='页码',exact=True).input_value()
    if page.get_by_text('轨迹',exact=True).count():
        page.get_by_text('轨迹',exact=True).last.click(); page.wait_for_timeout(500); result['trace']=page.locator('body').inner_text()[-40000:]
    assert not result['errors'], result['errors']
    assert int(result['page']) > 200, result['page']
    assert re.search(r'pdf_indexs*{[^}]*"action":s*"ingest"',result.get('trace',''))
    assert re.search(r'pdf_indexs*{[^}]*"action":s*"query"',result.get('trace',''))
    assert any(c.get('action')=='open' and c.get('page')==int(result['page']) and c.get('version') for c in result['calls'])
    assert rd.get_by_role('button',name='返回上次位置').count()
    page.screenshot(path=str(base/'longbook-live.png'))
    rd.get_by_role('button',name='返回上次位置').click(); page.wait_for_timeout(1000)
    result['returnPage']=rd.get_by_role('textbox',name='页码',exact=True).input_value()
    assert result['returnPage']=='1', result['returnPage']
    (base/'longbook-live-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({'seconds':result['seconds'],'page':result['page'],'calls':result['calls'],'errors':result['errors']},ensure_ascii=False)); browser.close()
