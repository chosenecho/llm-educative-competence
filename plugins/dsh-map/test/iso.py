import base64
import subprocess
from pathlib import Path

src = Path(__file__).resolve().parents[1]
script = '''set -eu
lab=/opt/ka-dsh-lab
root=$(mktemp -d "$lab/home/lab/map-p0.XXXXXX")
iso=${root#"$lab"}
profile=$root/.dsh/profiles/web
mkdir -p "$profile/node_modules/dsh-map-p0" "$root/work"
cd "$profile/node_modules/dsh-map-p0"
'''
for f in ['package.json','contract.mjs','fixture-server.mjs','index.mjs','cordis.patch.yml','test/probe.mjs']:
    data = (src/('test' if f in ['index.mjs','package.json','cordis.patch.yml'] else '')/f).read_bytes()
    if f == 'package.json':
        data = data.replace(b'./index.mjs', b'./probe.mjs')
    script += 'echo '+base64.b64encode(data).decode()+' | base64 -d > '+Path(f).name+'\n'
script += '''cd "$profile"
echo '{"name":"map-iso","private":true,"dsh":{"profile":{"bundles":["@deepseek-ai/dsh-base","@deepseek-ai/dsh-web-app","dsh-map-p0"]}},"dependencies":{"dsh-map-p0":"0.0.1"}}' > package.json
chown -R ka-dsh:ka-dsh "$root"
echo "$iso"
systemd-run --wait --pipe --collect -p RootDirectory=$lab -p BindReadOnlyPaths=/usr -p MountAPIVFS=yes -p PrivateNetwork=yes -p WorkingDirectory=$iso/work -p User=ka-dsh -p RuntimeMaxSec=7 -p TimeoutStopSec=2 /usr/bin/env -i TMPDIR=$iso/work HOME=$iso DSH_HOME=$iso/.dsh DSH_TELEMETRY_MODE=DISABLED PATH=/node/bin:/usr/bin:/bin LANG=C.UTF-8 /node/bin/node /app/node_modules/@deepseek-ai/dsh/lib/bin.js web --no-open --host 127.0.0.1 --port 18967 > "$root/out" 2>&1 || true
grep -E '^P0 |^Main processes' "$root/out" || true
systemctl is-active ka-dsh.service
grep -qx 'P0 PASS' "$root/out"
grep -q 'code=exited/status=0' "$root/out"
cd "$lab"
rm -rf -- "$root"
'''
subprocess.run(['ssh','pc-gpu','wsl.exe -u root -- bash -s'],input=script.encode(),check=True)


