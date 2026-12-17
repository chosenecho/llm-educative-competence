from pathlib import Path
import base64,subprocess,re,time
src=Path(__file__).resolve().parents[1]
files=['package.json','index.mjs','files.mjs','client.js','cordis.patch.yml']
script='''set -eu
lab=/opt/ka-dsh-lab
root=$(mktemp -d "$lab/home/lab/map-ui.XXXXXX")
iso=\${root#"$lab"}
profile=$root/.dsh/profiles/web
mkdir -p "$profile/node_modules/dsh-map" "$root/work"
cd "$profile/node_modules/dsh-map"
'''
for name in files:
 data=(src/name).read_bytes()
 if name=='package.json': data=data.replace(b'./client.js',b'./bundle.js')
 script+='echo '+base64.b64encode(data).decode()+' | base64 -d > '+name+'\n'
script+='''cd "$profile"
echo '{"name":"map-iso","private":true,"dsh":{"profile":{"bundles":["@deepseek-ai/dsh-base","@deepseek-ai/dsh-web-app","dsh-map"]}},"dependencies":{"dsh-map":"0.1.0"}}' > package.json
chown -R ka-dsh:ka-dsh "$root"
unit=map-ui-$(basename "$root")
systemd-run --no-block --collect --unit="$unit" -p RootDirectory=$lab -p BindReadOnlyPaths=/usr -p MountAPIVFS=yes -p WorkingDirectory=$iso/work -p User=ka-dsh -p RuntimeMaxSec=150 -p TimeoutStopSec=2 /usr/bin/env -i TMPDIR=$iso/work HOME=$iso DSH_HOME=$iso/.dsh DSH_TELEMETRY_MODE=DISABLED PATH=/node/bin:/usr/bin:/bin LANG=C.UTF-8 /node/bin/node /app/node_modules/@deepseek-ai/dsh/lib/bin.js web --no-open --host 0.0.0.0 --port 18967 >/dev/null 2>&1
'''
for i in range(30):
 try:
  subprocess.check_output(['ssh','pc-gpu','wsl.exe -u root -- bash -s'],input=script.encode(),timeout=30);break
 except subprocess.CalledProcessError:
  time.sleep(1)
else: raise RuntimeError('isolated service did not launch')
check='''set -eu
unit=$(systemctl list-units --all 'map-ui-map-ui.*' --no-legend --plain | awk '{print $1;exit}')
root=$(find /opt/ka-dsh-lab/home/lab -maxdepth 1 -type d -name 'map-ui.*' | sort | tail -1)
for i in $(seq 1 30); do
 url=$(journalctl -u "$unit" --no-pager -o cat | grep -o 'http://127.0.0.1:18967/?token=[a-zA-Z0-9_-]*' | tail -1 || true)
 [ -n "$url" ] && break
 sleep .5
done
printf '%s\n%s\n%s\n' "$unit" "$root" "$url"
'''
lines=subprocess.check_output(['ssh','pc-gpu','wsl.exe -u root -- bash -s'],input=check.encode(),timeout=35).decode().splitlines()
if len(lines)<3 or not lines[2].startswith('http://127.0.0.1:18967/?token='):raise RuntimeError('service auth URL unavailable')
print('\n'.join(lines))

