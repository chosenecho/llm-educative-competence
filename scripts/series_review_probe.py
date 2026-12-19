"""Inspect the existing lab UI without submitting model requests."""
import json
import re
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright

out = Path('/mnt/d/Compute/ka-review-20261217/evidence')
out.mkdir(exist_ok=True)
log = Path('/var/log/ka-dsh-web.log').read_text(errors='replace')
match = re.search(r'http://127\.0\.0\.1:18958/\?token=([\w-]+)', log)
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    root = Path('/mnt/d/Compute/ka-review-20261217')
    bundles = {name: (root / ('dsh-' + name) / 'bundle.js').read_bytes() for name in ('writing', 'reading', 'drawing')}
    bundles['explore-together'] = (root / 'dsh-explore-together' / 'client.js').read_bytes()
    def override(route):
        url = route.request.url
        if '/ka-pdf-index' in url:
            route.fulfill(status=503, body='unavailable')
            return
        for name, data in bundles.items():
            if 'dsh-' + name in url and ('client' in url or 'bundle' in url):
                route.fulfill(status=200, content_type='text/javascript', body=data)
                return
        route.continue_()
    page.route('**/*', override)
    url = 'http://127.0.0.1:18958/' + ('?token=' + match.group(1) if match else '')
    page.goto(url, wait_until='networkidle', timeout=30000)
    page.evaluate("history.replaceState(null,'',location.pathname)")
    page.wait_for_timeout(2000)
    page.screenshot(path=str(out / 'initial.png'))
    (out / 'initial.txt').write_text(page.locator('body').inner_text(), encoding='utf8')
    page.get_by_text('New Session', exact=True).last.click()
    page.wait_for_timeout(1500)
    page.get_by_role('button', name='Account menu').click()
    (out / 'account.txt').write_text(page.locator('body').inner_text(), encoding='utf8')
    page.get_by_text('Settings', exact=True).last.click()
    page.wait_for_timeout(1000)
    (out / 'settings.txt').write_text(page.locator('body').inner_text(), encoding='utf8')
    page.get_by_text('一起探索 · Explore Together', exact=True).click()
    page.wait_for_timeout(1500)
    page.screenshot(path=str(out / 'explore-settings.png'))
    (out / 'explore-settings.txt').write_text(page.locator('body').inner_text(), encoding='utf8')
    page.get_by_text('General', exact=True).last.click()
    page.get_by_text('Dark', exact=True).click()
    page.get_by_text('一起探索 · Explore Together', exact=True).click()
    page.wait_for_timeout(1000)
    page.screenshot(path=str(out / 'explore-dark.png'))
    page.get_by_text('General', exact=True).last.click()
    page.get_by_text('Light', exact=True).click()
    page.get_by_role('button', name='Close', exact=True).click()
    page.get_by_role('button', name='Open right sidebar').click()
    page.wait_for_timeout(1000)
    for name, label in [('writing', '写作'), ('reading', '阅读'), ('drawing', '绘画')]:
        page.get_by_role('button', name=label, exact=True).click()
        page.wait_for_timeout(1000)
        if name == 'writing':
            path = 'series-review-' + uuid4().hex + '.md'
            page.get_by_role('textbox', name='文稿路径').fill(path)
            page.get_by_role('button', name='新建文稿').click()
            editor = page.get_by_role('textbox', name='写作正文')
            editor.wait_for(timeout=10000)
            editor.fill('独立使用验收文稿')
            page.wait_for_timeout(1800)
            (out / 'writing-path.txt').write_text(path, encoding='utf8')
        if name == 'reading':
            page.get_by_role('button', name='选择 PDF').click()
            page.get_by_role('textbox', name='PDF 路径').fill('reading-demo.pdf')
            page.get_by_role('button', name='打开 PDF', exact=True).click()
            page.get_by_role('img', name='PDF 第 1 页').wait_for(timeout=15000)
            page.get_by_role('button', name='下一页', exact=True).click()
            page.get_by_role('img', name='PDF 第 2 页').wait_for(timeout=15000)
            page.get_by_role('button', name='搜索', exact=True).click()
            page.get_by_role('textbox', name='搜索关键词').fill('bridge')
            page.get_by_role('button', name='查找', exact=True).click()
            page.wait_for_timeout(3000)
            (out / 'search.txt').write_text(page.locator('body').inner_text(), encoding='utf8')
            page.screenshot(path=str(out / 'search.png'))
            result_text = page.locator('body').inner_text()
            assert '索引不可用，已改用局部搜索' in result_text and '匹配词 bridge' in result_text, 'Fallback search did not display a result'
            page.get_by_role('button', name='关闭面板', exact=True).click()
        if name == 'drawing':
            canvas = page.get_by_role('img', name='绘画画布')
            canvas.wait_for(timeout=10000)
            box = canvas.bounding_box()
            page.mouse.move(box['x'] + box['width'] * .25, box['y'] + box['height'] * .25)
            page.mouse.down()
            page.mouse.move(box['x'] + box['width'] * .45, box['y'] + box['height'] * .35, steps=15)
            page.mouse.up()
            page.wait_for_timeout(2000)
            assert canvas.locator('[data-id]').count() > 0, 'Stroke was not drawn'
            assert '已保存到工作区' in page.locator('body').inner_text(), 'Drawing did not save'
        page.screenshot(path=str(out / (name + '.png')))
        (out / (name + '.txt')).write_text(page.locator('body').inner_text(), encoding='utf8')
        page.get_by_role('button', name='New tab').click()
        page.wait_for_timeout(500)
    page.screenshot(path=str(out / 'new-session.png'))
    (out / 'new-session.txt').write_text(page.locator('body').inner_text(), encoding='utf8')
    buttons = page.get_by_role('button').evaluate_all("es=>es.map(e=>({text:e.innerText,label:e.getAttribute('aria-label'),title:e.title}))")
    (out / 'buttons.json').write_text(json.dumps(buttons, ensure_ascii=False, indent=2), encoding='utf8')
    (out / 'errors.json').write_text(json.dumps(errors, ensure_ascii=False), encoding='utf8')
    print(json.dumps(buttons, ensure_ascii=False))
    browser.close()
