"""Configure only the isolated profile for the existing model gateway."""
import subprocess,time,json,shutil
from pathlib import Path
S=Path('/mnt/d/Compute/ka-review-20261217')
B=Path('/opt/ka-dsh-lab/home/lab/series-isolated/writing')
subprocess.run(['systemctl','stop','series-review-writing'],stderr=subprocess.DEVNULL)
profile=B/'home/.dsh/profiles/web'
config=json.loads((profile/'package.json').read_text())
for name in ['reading','drawing']:
 target=profile/'node_modules'/('dsh-'+name);target.mkdir(exist_ok=True)
 for source in (S/('dsh-'+name)).iterdir():
  if source.is_file() and source.suffix in {'.mjs','.js','.json','.yml'}:shutil.copy2(source,target/source.name)
 if 'dsh-'+name not in config['dsh']['profile']['bundles']:config['dsh']['profile']['bundles'].append('dsh-'+name)
(profile/'package.json').write_text(json.dumps(config))
shutil.copy2('/opt/ka-dsh-lab/work/reading-demo.pdf',B/'home/reading-demo.pdf')
subprocess.run(['chown','-R','ka-dsh:ka-dsh',str(profile)],check=True)
p=B/'home/.dsh/profiles/web/cordis.patch.yml'
s=p.read_text().replace('http://127.0.0.1:18971/v1','http://127.0.0.1:13426/v1').replace('eh-local','auto/deepseek-v4.1-flash').replace('maxTokens: 1536','maxTokens: 2048')
p.write_text(s)
log=B/'logs/web.log';log.write_text('')
subprocess.run(['systemd-run','--collect','--unit=series-review-writing','--uid=ka-dsh','-p','RootDirectory=/opt/ka-dsh-lab','-p','BindReadOnlyPaths=/usr','-p','MountAPIVFS=yes','-p','TemporaryFileSystem=/tmp:mode=1777','-p','StandardOutput=append:'+str(log),'-p','StandardError=inherit','/home/lab/series-isolated/writing/start.sh'],check=True)
for _ in range(40):
 time.sleep(.5)
 if '18970/?token=' in log.read_text():break
else:raise RuntimeError('startup failed')
