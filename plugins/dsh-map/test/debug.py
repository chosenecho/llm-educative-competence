#!/usr/bin/env python3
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


