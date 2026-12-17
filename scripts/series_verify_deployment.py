import json,time
from pathlib import Path
from playwright.sync_api import sync_playwright

out=Path('/mnt/d/Compute/ka-review-20261217/evidence/deployed-icons')
out.mkdir(parents=True,exist_ok=True)
log=Path('/var/log/ka-dsh-web.log').read_text()
token=log.split('18958/?token=')[-1].split()[0]
errors=[]
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1440,'height':900})
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:18958/?token='+token,wait_until='networkidle')
    if page.get_by_text('Continue',exact=True).count():page.get_by_text('Continue',exact=True).click()
    if page.get_by_text('New Session',exact=True).count():page.get_by_text('New Session',exact=True).last.click()
    page.wait_for_timeout(2000)
    print(page.locator('body').inner_text()[-2000:],flush=True)
    page.get_by_role('button',name='Open right sidebar',exact=True).click()
    entries=page.locator('[data-sidebar-right-guide-entry]')
    print('entries',entries.count(),flush=True)
    rows=[]
    for kind in ['writing','reading','drawing']:
        el=page.locator('[data-sidebar-right-guide-entry="'+kind+'"]')
        el.wait_for(timeout=15000)
        svg=el.locator('svg')
        rows.append({'kind':kind,'svg':svg.evaluate('(e)=>e.outerHTML')})
        assert 'placeholderInk' not in rows[-1]['svg']
        assert '0 0 24 24' in rows[-1]['svg']
    page.screenshot(path=str(out/'icons.png'))
    assert len({r['svg'] for r in rows})==3 and not errors,errors
    (out/'result.json').write_text(json.dumps({'pass':True,'icons':rows,'pageErrors':errors},ensure_ascii=False,indent=2))
    print('PASS',flush=True)
    browser.close()
