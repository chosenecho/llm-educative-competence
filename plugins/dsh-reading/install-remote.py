import json,tarfile,os,shutil,subprocess
from pathlib import Path
root=Path('/opt/ka-dsh-lab'); profile=root/'home/lab/.dsh/profiles/web'; target=profile/'node_modules/dsh-reading'
target.mkdir(exist_ok=True)
with tarfile.open('/mnt/d/Compute/reading-deploy.tar') as t:t.extractall(target,filter='data')
modules=target/'node_modules/@deepseek-ai';modules.mkdir(parents=True,exist_ok=True)
link=modules/'dsh-tools'
if not link.is_symlink():link.symlink_to('/app/node_modules/@deepseek-ai/dsh-tools')
p=profile/'package.json';v=json.loads(p.read_text()); backup=profile/'package.json.before-reading'
if not backup.exists():shutil.copy2(p,backup)
if 'dsh-reading' not in v['dsh']['profile']['bundles']:v['dsh']['profile']['bundles'].append('dsh-reading')
v['dependencies']['dsh-reading']='0.1.0';p.write_text(json.dumps(v,indent=2))
if not (root/'work/reading-demo.pdf').exists():shutil.copy2('/mnt/d/Compute/reading-demo.pdf',root/'work/reading-demo.pdf')
subprocess.run(['chown','-R','ka-dsh:ka-dsh',str(target)],check=True)
subprocess.run(['chown','ka-dsh:ka-dsh',str(p),str(root/'work/reading-demo.pdf')],check=True)
subprocess.run(['systemctl','restart','ka-dsh.service'],check=True)
print('reading installed')


