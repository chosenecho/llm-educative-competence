"""After deployment: python -B plugins/dsh-drawing/p01-acceptance.py
Real Harness UI only. Requires the existing pc-gpu tunnel. No chat submission.
"""
import json
import os
import re
import sys
import tempfile
import traceback
from pathlib import Path
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.dsh_lab import open as lab


def require(condition):
    if not condition:
        raise AssertionError()


def verify(page, root, out, report):
    def step(name):
        report['stage'] = name
        print(name, flush=True)

    def shot(name):
        root.screenshot(path=out / (name + '.png'), animations='disabled')
        report['screenshots'].append(name + '.png')

    def button(name):
        return root.get_by_role('button', name=name, exact=True)

    def item(name):
        return button(name).or_(root.get_by_role('menuitem', name=name, exact=True))

    step('New session and drawing panel')
    new = page.get_by_role('button', name='新建会话', exact=True).last
    new.click(timeout=15000)
    entry = page.get_by_role('button', name='绘画', exact=True)
    if not entry.is_visible():
        page.get_by_role('button', name=re.compile('^(打开右侧边栏|展开右侧边栏|新标签页)$')).first.click()
    entry.click()
    svg = root.get_by_role('img', name='绘画画布', exact=True)
    objects = svg.locator('[data-id]')
    expect(svg).to_be_visible()
    expect(objects).to_have_count(0)
    expect(button('撤销')).to_be_disabled()
    shot('01-empty')

    def point(x, y):
        return svg.evaluate('''(s, xy) => {
            const p = new DOMPoint(...xy).matrixTransform(s.getScreenCTM());
            if (!s.contains(document.elementFromPoint(p.x,p.y))) throw Error('covered');
            return [p.x,p.y];
        }''', [x, y])

    def drag(start, end):
        a, b = point(*start), point(*end)
        page.mouse.move(*a)
        page.mouse.down()
        try:
            page.mouse.move(*b, steps=18)
        finally:
            page.mouse.up()

    def artwork():
        return objects.evaluate_all('''els => els.map(e=>[e.localName,e.textContent,
            ...['d','x','y','width','height','stroke','stroke-width','fill','font-size',
                'transform'].map(a=>e.getAttribute(a))])''')

    step('Brush color and width')
    button('画笔').click()
    color = root.get_by_label('颜色', exact=True)
    size = root.get_by_label('笔画粗细', exact=True)
    if not color.is_visible():
        button('颜色').click()
    color.fill('#c02658')
    expect(color).to_have_value('#c02658')
    if not size.is_visible():
        button('笔画粗细').click()
    old = size.input_value()
    for _ in range(4):
        size.press('ArrowRight')
    width = size.input_value()
    require(float(width) > float(old))
    report['brushWidth'] = width
    page.keyboard.press('Escape')
    drag((150, 140), (840, 255))
    path = svg.locator('path[data-id]')
    expect(path).to_be_visible()
    expect(path).to_have_attribute('stroke', re.compile('^#c02658$', re.I))
    expect(path).to_have_attribute('stroke-width', width)
    require(path.evaluate('p=>p.getTotalLength()') > 500)

    step('Partial erase, arrow, fit')
    button('橡皮擦').click()
    drag((500,140),(500,250))
    expect(path).to_have_count(2)
    button('撤销').click()
    expect(path).to_have_count(1)
    button('形状').click()
    item('箭头').click()
    drag((130,310),(720,460))
    expect(path).to_have_count(2)
    button('撤销').click()
    w = svg.bounding_box()['width']
    button('放大').click()
    require(svg.bounding_box()['width'] > w)
    button('适应窗口').click()
    require(abs(svg.bounding_box()['width'] - w) < 1)
    step('Rectangle')
    button('形状').click()
    item('矩形').click()
    drag((180, 350), (530, 610))
    rect = svg.locator('rect[data-id]')
    expect(rect).to_be_visible()
    require(rect.evaluate('r=>r.getBBox().width>300 && r.getBBox().height>200'))
    expect(objects).to_have_count(2)
    before = artwork()

    step('Text')
    label = 'P01-' + uuid4().hex[:6]
    report['label'] = label
    text = svg.locator('text[data-id]')
    field = root.get_by_role('dialog').get_by_role('textbox')
    prompts = []

    def handle(dialog):
        if dialog.type == 'prompt' and '文字' in dialog.message:
            prompts.append(True)
            dialog.accept(label)
        else:
            dialog.dismiss()

    page.on('dialog', handle)
    button('文字').click()
    if not prompts and not field.is_visible():
        page.mouse.click(*point(650, 510))
    if not prompts:
        field.fill(label)
        submit = root.get_by_role('button', name=re.compile('^(确定|插入|添加|插入文字|添加文字|完成)$'))
        if submit.is_visible():
            submit.click()
        else:
            field.press('Enter')
    if not text.count():
        page.mouse.click(*point(650, 510))
    page.remove_listener('dialog', handle)
    expect(text).to_be_visible()
    expect(text).to_have_text(label)
    expect(objects).to_have_count(3)
    saved = artwork()
    step('Single selection after zoom')
    button('放大').click()
    button('选择').click()
    drag((350,350),(400,380))
    expect(root).to_contain_text('已选 1 个对象')
    require([i for i,(u,v) in enumerate(zip(saved,artwork())) if u!=v]==[1])
    button('撤销').click()
    require(saved==artwork())
    button('适应窗口').click()

    files = button('文件操作')
    blank = item('新建作品')
    recent = root.locator('button.dd-recent')
    step('Save to workspace')
    files.click()
    root.get_by_label('文件菜单').get_by_role('button',name='保存作品').click()
    expect(root).to_contain_text('已保存', timeout=12000)
    if not blank.is_visible():
        files.click()
    shot('02-files')
    blank.click()
    expect(objects).to_have_count(0)
    step('Reopen the only synthetic recent drawing')
    files.click()
    expect(recent).to_have_count(1)
    expect(recent).to_contain_text('.svg')
    expect(recent.locator('img')).to_be_visible()
    recent.click()
    expect(root).to_contain_text('已打开工作区作品', timeout=12000)
    expect(objects).to_have_count(3)
    require(artwork() == saved)
    expect(text).to_be_visible()
    if blank.is_visible() or recent.is_visible():
        page.keyboard.press('Escape')
    shot('03-reopened')

    def menu(narrow=False):
        files.click()
        expect(blank).to_be_visible()
        if narrow:
            measure('05-menu-320')
        page.keyboard.press('Escape')
        expect(blank).to_be_hidden()
        expect(files).to_be_focused()

    def measure(name):
        shot(name)
        metrics = root.evaluate('''e=>{
            const box=e.getBoundingClientRect(), bad=[];
            for(const n of e.querySelectorAll('button,input,select,header,footer,[role=toolbar],'+
                '[role=menu],[role=dialog],svg[role=img]')) {
                const r=n.getBoundingClientRect();
                if (!r.width || getComputedStyle(n).visibility==='hidden') continue;
                if (r.left<box.left-0.5 || r.right>box.right+0.5 ||
                    (n.matches('header,footer,[role=toolbar],[role=menu],[role=dialog]') &&
                     n.scrollWidth>n.clientWidth)) bad.push([n.tagName,r.left-box.left,r.width]);
            }
            return {width:box.width,overflow:e.scrollWidth-e.clientWidth,bad};
        }''')
        report[name] = metrics
        require(abs(metrics['width'] - 320) < .5 and metrics['overflow'] == 0 and not metrics['bad'])
        expect(svg).to_be_visible()
        require(artwork() == saved)

    step('Synthetic replacement and group persistence')
    jobs, results = [], {}
    def route(r):
        data = r.request.post_data_json
        if data['action'] == 'poll' and jobs:
            r.fulfill(json=jobs.pop(0))
        elif data['action'] == 'claim' and data['id'].startswith('fixture-'):
            r.fulfill(json={'claimed': True})
        elif data['action'] == 'ack' and data['id'].startswith('fixture-'):
            results[data['id']] = data['result']
            r.fulfill(json={'ok': True})
        else:
            r.continue_()

    def job(action, turn=None, **args):
        key = 'fixture-' + uuid4().hex
        jobs.append(dict(id=key, turn=turn or {}, args=dict(action=action, **args)))
        for _ in range(60):
            page.wait_for_timeout(100)
            if key in results:
                return results.pop(key)
        raise AssertionError(action + ' timeout')

    page.route('**/dsh-drawing',route)
    state=job('state')
    parts=[dict(type='circle',x=360,y=480,r=120,fill='#8fce53',stroke='#166434')]
    parts += [dict(type='path',d=f'M360 362 Q{x} 480 360 598',stroke='#166434',strokeWidth=12) for x in (240,480)]
    require(job('replace',turn=state['snapshot'],id=rect.get_attribute('data-id'),objects=parts)['success'])
    group=svg.locator('[data-id^="dshg-"]')
    expect(group).to_have_count(3)
    def positions():
        return group.evaluate_all('els=>els.map(e=>e.getAttribute("transform"))')
    def move_group(x,y):
        start=positions()
        drag((x,y),(x+65,y+30))
        expect(root).to_contain_text('已选 3 个对象')
        moved=positions()
        require(len(set(moved))==1 and moved!=start)
        button('撤销').click()
        require(positions()==start)
        button('重做').click()
        require(positions()==moved)
        return moved
    report['group']=move_group(360,480)
    expect(root).to_contain_text('已保存',timeout=12000)
    files.click()
    blank.click()
    expect(objects).to_have_count(0)
    files.click()
    recent.first.click()
    expect(group).to_have_count(3)
    require(positions()==report['group'])
    button('选择').click()
    report['reopened']=move_group(425,510)
    page.mouse.click(*point(900,400))
    saved=artwork()
    shot('group-reopened')
    step('Escape restores file button focus')
    menu()
    step('320px plugin container and menu')
    # Constrain only the panel allocation. Leave internal CSS and overflow unchanged.
    root.evaluate('''e=>{for(const p of ['width','max-width'])
        e.style.setProperty(p,'320px','important')}''')
    root.evaluate('e=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(true))))')
    measure('04-panel-320')
    menu(narrow=True)


def main():
    out = Path(tempfile.mkdtemp(prefix='drawing-p01-', dir=os.environ['TEMP']))
    report = dict(stage='Login', status='failed', screenshots=[], blocked=0, pageErrors=0)
    print(out, flush=True)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={'width': 1500, 'height': 940}, locale='zh-CN')
            page.set_default_timeout(8000)
            root = page.get_by_role('region', name='绘画工作区', exact=True)

            def block(route):
                report['blocked'] += 1
                route.abort()

            page.route(re.compile(r'/(?:api/session/send|chat/completions|v1/responses|v1/messages)(?:[/?]|$)'), block)
            page.on('pageerror', lambda _: report.update(pageErrors=report['pageErrors'] + 1))
            try:
                page.goto(lab.login_url('pc-gpu'), wait_until='domcontentloaded', timeout=20000)
                verify(page, root, out, report)
                require(not report['blocked'] and not report['pageErrors'])
            except Exception:
                try:
                    if report['screenshots'] and root.is_visible():
                        root.screenshot(path=out / 'failure.png', timeout=2500)
                except Exception:
                    pass
                raise
            finally:
                browser.close()
            report.update(status='passed', stage='Complete')
    except Exception as error:
        # Playwright exceptions can contain the login URL. Keep only local line numbers.
        report.update(error=type(error).__name__, lines=[f.lineno for f in
                      traceback.extract_tb(error.__traceback__) if f.filename == __file__])
    finally:
        (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    print(report['status'], report['stage'])
    return int(report['status'] != 'passed')


if __name__ == '__main__':
    sys.exit(main())
