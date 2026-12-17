"""Offline Chromium probe for the bundled Markdown view. No model or user files."""
from pathlib import Path
from playwright.sync_api import sync_playwright

bundle = (Path(__file__).resolve().parents[1] / 'plugins/dsh-writing/bundle.js').read_text(encoding='utf8')
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.route('**/*', lambda r: r.fulfill(content_type='text/html', body='<div style="height:400px" id="panel"></div>'))
    page.goto('http://localhost/')
    page.evaluate('''() => {
      window.__ModuleLoader__={load:p=>p.factory(()=>({}))}
      window.fetch=async(_,options)=>{
        const {action,text}=JSON.parse(options.body)
        if(action==='save')window.disk=text
        if(action==='read' && JSON.parse(options.body).version==='v1')return {ok:true,json:async()=>({unchanged:true,version:'v1'})}
        return {ok:true,json:async()=>({text:disk,workspaceId:'test',version:'v1'})}
      }
    }''')
    page.add_script_tag(content=bundle.replace('const editors=new Map()', 'const editors=new Map();window.m=editor("probe");window.md=WritingMarkdown'))
    draft = '\n'.join(['旧定义'] + [f'段落{i}' for i in range(2000)] + ['待修改定义','总结不改'])
    page.evaluate('''async text=>{
      window.disk=text
      if(!await m.open('read','probe.md'))throw Error(m.snapshot().status)
      window.api=md.mount(document.querySelector('#panel'),m,()=>{})
      m.bind(api)
      m.subscribe(()=>queueMicrotask(()=>api.sync(m.snapshot())))
    }''', draft)
    def run(action, **kwargs):
        result = page.evaluate('args=>m.run(args)',dict(action=action,**kwargs))
        assert result['success'], result
        return result
    run('nativeBegin', id='1',path='probe.md',reading=True)
    page.locator('.cm-content').focus()
    page.keyboard.press('Control+Home')
    page.keyboard.insert_text('手改')
    run('nativeEnd',id='1',version='v1')
    run('nativeBegin',id='2',path='probe.md')
    assert page.evaluate('disk')=='手改'+draft
    page.evaluate("disk=disk.replace('待修改定义','新定义')")
    run('nativeEnd',id='2')
    page.get_by_text('新定义',exact=True).first.wait_for(timeout=3000)
    assert page.evaluate('m.snapshot().text')=='手改'+draft.replace('待修改定义','新定义')
    run('undo')
    assert page.evaluate('disk')=='手改'+draft
    run('redo')
    assert page.evaluate('disk')=='手改'+draft.replace('待修改定义','新定义')
    assert not errors, errors
    browser.close()
    print('PASS Chromium bundle, 2003 lines, manual input during read, reveal, local edit, undo/redo')
