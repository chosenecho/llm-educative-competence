"""Run on the lab Web profile. Creates synthetic drawings. No model requests."""
import sys
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.dsh_lab import open as lab


def verify(page):
    errors, jobs, results = [], [], {}
    page.on('pageerror', lambda error: errors.append(str(error)[:120]))
    page.set_default_timeout(6000)

    # Only synthetic tool jobs are intercepted. Save/load go to the real workspace.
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

    def click(name):
        if name == '绘画' and not page.get_by_role('button', name=name, exact=True).count():
            page.get_by_role('button', name='打开右侧边栏', exact=True).click()
        page.get_by_role('button', name=name, exact=True).first.click()

    def drag(x,y,dx,dy):
        b = svg.bounding_box()
        mouse = page.mouse
        mouse.move(b['x']+x,b['y']+y)
        mouse.down()
        mouse.move(b['x']+x+dx,b['y']+y+dy,steps=24)
        mouse.up()

    page.route('**/dsh-drawing',route)
    click('绘画')
    svg = page.locator('svg[viewBox="0 0 1200 800"]').first
    paths, circles = svg.locator('path'), svg.locator('circle')
    expect(svg).to_be_visible()
    page.wait_for_timeout(450)
    assert not svg.locator('[data-id]').count()
    click('画笔')
    drag(100,90,180,0)
    expect(paths).to_have_count(1)
    original = paths.first.get_attribute('d')
    click('橡皮擦')
    drag(190,50,0,80)
    expect(paths).to_have_count(2)
    a,b = paths.evaluate_all('els=>els.map(e=>e.getBoundingClientRect().toJSON())')
    assert a['right'] < b['left'] and min(a['width'],b['width']) > 40
    click('撤销')
    expect(paths).to_have_count(1)
    assert paths.first.get_attribute('d') == original
    click('重做')
    expect(paths).to_have_count(2)
    click('圆')
    drag(345,245,76,0)
    click('橡皮擦')
    drag(390,245,58,0)
    expect(circles).to_have_count(0)
    expect(paths).to_have_count(2)
    click('撤销')
    expect(circles).to_have_count(1)
    click('选择')
    drag(421,245,25,0)
    assert circles.first.get_attribute('transform') != 'translate(0 0)'
    print('PASS partial erasure, object erasure, undo/redo, drag')
    page.wait_for_timeout(1600)
    state = job('state')
    assert state['path'] and not state['dirty'], state.keys()
    circle = state['document']['objects'][-1]
    x,y = circle['x']+circle['tx'],circle['y']+circle['ty']
    objects = [dict(type='circle',x=x,y=y,r=130,fill='#8fce53',stroke='#166434')]
    objects += [dict(type='path', d=f'M{x} {y-128} Q{x+i} {y} {x} {y+128}',stroke='#166434',strokeWidth=14) for i in (-200,-85,85,200)]
    args = dict(turn=state['snapshot'],id=circle['id'],objects=objects)
    assert job('replace',**args)['success']
    expect(paths).to_have_count(6)
    assert 'error' in job('replace',**args)
    click('撤销')
    expect(paths).to_have_count(2)
    expect(circles).to_have_attribute('stroke',circle['stroke'])
    click('重做')
    expect(paths).to_have_count(6)
    print('PASS simulated replacement, stale version, one-step undo/redo')
    page.wait_for_timeout(1300)
    recent = page.get_by_label('最近作品')
    recent.select_option(value=state['path'])
    page.wait_for_timeout(500)
    now = job('state')
    assert now['snapshot']['generation'] != state['snapshot']['generation'] and not now['dirty']
    assert 'error' in job('remove', turn=state['snapshot'], id=now['document']['objects'][0]['id'])
    expect(paths).to_have_count(6)
    for ext in ['svg','png']:
        with page.expect_download() as info:
            click('下载 '+ext.upper())
        dl = info.value
        assert dl.suggested_filename == Path(state['path']).stem+'.'+ext
        content = dl.path().read_bytes()
        assert content.count(b'<path ') == 6 if ext=='svg' else content.startswith(b'\x89PNG')
    print('PASS recent, stale generation, SVG/PNG downloads')
    page.reload()
    page.locator('[contenteditable=true]').first.wait_for()
    if not svg.is_visible():
        click('绘画')
    expect(paths).to_have_count(6)
    expect(circles).to_have_attribute('fill','#8fce53')
    now = job('state')
    assert job('save', turn=now['snapshot'])['success']
    now = job('state')
    assert job('undo', turn=now['snapshot'])['success']
    now = job('state')
    assert job('redo', turn=now['snapshot'])['success']
    now = job('state')
    assert job('close',turn=now['snapshot'])['success']
    expect(svg).not_to_be_visible()
    assert 'error' in job('remove', turn=now['snapshot'], id=now['document']['objects'][0]['id'])
    expect(svg).not_to_be_visible()
    click('绘画')
    expect(paths).to_have_count(6)
    print('PASS simulated AI save, undo, redo, close and stale request')
    assert not errors, errors
    print('PASS reload',state['path'])


if __name__ == '__main__':
    if not lab.existing_tunnel('pc-gpu'):
        raise SystemExit('Open the lab SSH tunnel first')
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width':1500,'height':940})
        try:
            page.goto(lab.login_url('pc-gpu'))
        except Exception:
            raise SystemExit('Lab login failed') from None
        verify(page)
        browser.close()
