import base64
import subprocess
from pathlib import Path

src = Path(__file__).resolve().parents[1]
script = '''set -eu
lab=/opt/ka-dsh-lab
root=$(mktemp -d "$lab/home/lab/map-p0.XXXXXX")
iso=${root#"$lab"}
profile=$root/.dsh/profiles/web
mkdir -p "$profile/node_modules/dsh-map" "$root/work"
cd "$profile/node_modules/dsh-map"
'''
for f in ['package.json','index.mjs','files.mjs','client.js','cordis.patch.yml']:
    data=(src/f).read_bytes()
    script += 'echo '+base64.b64encode(data).decode()+' | base64 -d > '+Path(f).name+'\n'
script += '''cd "$profile"
echo '{"name":"map-iso","private":true,"dsh":{"profile":{"bundles":["@deepseek-ai/dsh-base","@deepseek-ai/dsh-web-app","dsh-map"]}},"dependencies":{"dsh-map":"0.1.0"}}' > package.json
chown -R ka-dsh:ka-dsh "$root"
unit=map-ui-$(basename "$root")
systemd-run --wait --pipe --collect -p RootDirectory=$lab -p BindReadOnlyPaths=/usr -p MountAPIVFS=yes --unit=$unit -p WorkingDirectory=$iso/work -p User=ka-dsh -p RuntimeMaxSec=75 -p TimeoutStopSec=2 /usr/bin/env -i TMPDIR=$iso/work HOME=$iso DSH_HOME=$iso/.dsh DSH_TELEMETRY_MODE=DISABLED PATH=/node/bin:/usr/bin:/bin LANG=C.UTF-8 /node/bin/node /app/node_modules/@deepseek-ai/dsh/lib/bin.js web --no-open --host 127.0.0.1 --port 18967 > "$root/out" 2>&1 &
for i in $(seq 1 60); do grep -q '?token=' "$root/out" && break; sleep .2; done
echo "$unit"
grep -o 'http://127.0.0.1:18967/?token=[a-zA-Z0-9_-]*' "$root/out" | head -1
'''
from playwright.sync_api import sync_playwright, expect
import re,time

def remote(script):
    return subprocess.check_output(['ssh','pc-gpu','wsl.exe -u root -- bash -s'],input=script.encode()).decode().strip()

def check(p,url):
    p.set_default_timeout(6000)
    p.on('pageerror',lambda e:print(str(e)[:100]))
    p.route('https://webapi.amap.com/**',lambda r:r.fulfill(content_type='application/javascript',body="""
    window.AMap={Map:class{constructor(el){this.el=el}on(){}destroy(){}clearMap(){this.el.textContent=''}setZoomAndCenter(){}},Marker:class{constructor(o){o.map.el.textContent='模拟标记'}on(){}},PlaceSearch:class{search(q,cb){cb('complete',{poiList:{pois:[{name:q,address:'杭州',location:{lng:120.15,lat:30.25}}]}})}}}
    """))
    def click(name):p.get_by_role('button',name=name,exact=True).first.click()
    try:p.goto(url)
    except Exception:raise RuntimeError('isolated web unavailable') from None
    p.wait_for_timeout(1700)
    if not p.get_by_role('button',name='地图',exact=True).count():click('打开右侧边栏')
    click('地图')
    root=p.locator('.dm-panel').first
    expect(root).to_be_visible()
    print('PASS sidebar',root.bounding_box())
    root.screenshot(path=str(src/'test'/'setup.png'))
    for i in range(2):root.locator('input').nth(i).fill('test-only-fixture')
    click('连接高德')
    root.get_by_placeholder('搜索地点').fill('西湖');click('搜索')
    expect(root).to_contain_text('模拟标记')
    root.get_by_placeholder('地点笔记').fill('傍晚散步');click('收藏');click('保存 *')
    expect(root).to_contain_text('已保存')
    click('打开');expect(root).to_contain_text('已打开');expect(root).to_contain_text('傍晚散步')
    print('PASS fixture search, marker, save and read')

if __name__=='__main__':
    lines=remote(script).splitlines();unit=lines[0]
    assert re.fullmatch('map-ui-map-p0[.][a-zA-Z0-9]{6}',unit)
    root='/opt/ka-dsh-lab/home/lab/'+unit[7:]
    tunnel=subprocess.Popen(['ssh','-o','ExitOnForwardFailure=yes','-N','-L','127.0.0.1:18967:127.0.0.1:18967','pc-gpu'])
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch();p=browser.new_page(viewport={'width':1500,'height':940})
            assert tunnel.poll() is None
            try:check(p,lines[1])
            except Exception:
                print(p.locator('body').inner_text()[-450:]);raise
    finally:
        tunnel.terminate();tunnel.wait()
        print(remote(f'systemctl stop {unit} || true\nrm -rf -- {root}\nsystemctl is-active ka-dsh.service\n'))
