"""Run one series plugin in an isolated copy of the compute host profile."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

LAB = Path('/opt/ka-dsh-lab')
BASE = LAB / 'home/lab/series-isolated'
SOURCE = Path('/mnt/d/Compute/ka-review-20261217')
name = sys.argv[1]
if name not in {'writing', 'reading', 'drawing', 'explore-together'}:
    raise SystemExit('unknown plugin')
root = BASE / name
profile = root / 'home/.dsh/profiles/web'
work = root / 'work'
logs = root / 'logs'
for path in (profile / 'node_modules', work, logs):
    path.mkdir(parents=True, exist_ok=True)
package = 'dsh-' + name
target = profile / 'node_modules' / package
target.mkdir(exist_ok=True)
for item in (SOURCE / package).iterdir():
    if item.name in {'node_modules', '__pycache__', 'markdown', 'venv'} or item.suffix in {'.png', '.pdf', '.tar', '.log'}:
        continue
    if item.is_file():
        shutil.copy2(item, target / item.name)
    elif item.name == 'skill':
        shutil.copytree(item, target / item.name, dirs_exist_ok=True)
if name == 'reading':
    subprocess.run(['npm', 'ci', '--omit=dev', '--ignore-scripts', '--no-audit', '--no-fund'], cwd=target, check=True)
link = profile / 'node_modules' / '@deepseek-ai'
if not link.is_symlink():
    link.symlink_to('/app/node_modules/@deepseek-ai', target_is_directory=True)
if name == 'reading' and not (work / 'reading-demo.pdf').exists():
    shutil.copy2(LAB / 'work/reading-demo.pdf',work)
meta = json.loads((target / 'package.json').read_text())
config = {'name':'series-isolated','private':True,'dsh':{'profile':{'bundles':['@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app',package]}},'dependencies':{package:meta['version']}}
(profile / 'package.json').write_text(json.dumps(config), encoding='utf8')
(profile / 'cordis.patch.yml').write_text('- id: agent-default-model\n  config:\n    provider: local-eh\n    model: eh-local\n- id: llm-pi-ai\n  config:\n    providers:\n      local-eh:\n        apiKeyEnv: EH_TEST_LOCAL_KEY\n        api: openai-completions\n        baseURL: http://127.0.0.1:18971/v1\n        models:\n          - id: eh-local\n            contextWindow: 32768\n            maxTokens: 1536\n            input: [text]\n- id: working-directory-context\n  disabled: true\n- id: session-title-llm\n  disabled: true\n', encoding='utf8')
inside = '/home/lab/series-isolated/' + name
startup = root / 'start.sh'
startup.write_text('#!/bin/bash\nexport EH_TEST_LOCAL_KEY=local-only HOME='+inside+'/home DSH_HOME='+inside+'/home/.dsh DSH_TELEMETRY_MODE=DISABLED PATH=/node/bin:/usr/bin:/bin LANG=C.UTF-8\ncd '+inside+'/work\nexec /node/bin/node /app/node_modules/@deepseek-ai/dsh/lib/bin.js web --no-open --host 127.0.0.1 --port 18970\n')
startup.chmod(0o755)
subprocess.run(['find',str(root),'!','-user','ka-dsh','-exec','chown','-h','ka-dsh:ka-dsh','{}','+'], check=True)
unit = 'series-review-' + name
log = logs / 'web.log'
if 'remove' in sys.argv:
    config['dsh']['profile']['bundles'].remove(package)
    config['dependencies'].clear()
    (profile / 'package.json').write_text(json.dumps(config))
    target.rename(root / ('removed-' + str(time.time_ns())))
log.write_text('')
subprocess.run(['systemd-run','--collect','--unit='+unit,'--uid=ka-dsh','-p','RootDirectory='+str(LAB),'-p','BindReadOnlyPaths=/usr','-p','MountAPIVFS=yes','-p','TemporaryFileSystem=/tmp:mode=1777','-p','StandardOutput=append:'+str(log),'-p','StandardError=inherit',inside+'/start.sh'],check=True)
for _ in range(40):
    time.sleep(.5)
    if '18970/' + '?token=' in log.read_text(errors='replace'):
        print('ready',name)
        break
else:
    subprocess.run(['systemctl','stop',unit])
    raise SystemExit('host startup failed')
