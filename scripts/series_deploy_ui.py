"""Deploy reviewed frontend files, preserving server logic and user data."""
from pathlib import Path
import hashlib,json,shutil,subprocess,time
source=Path('/mnt/d/Compute/ka-review-20261217')
profile=Path('/opt/ka-dsh-lab/home/lab/.dsh/profiles/web')
backup=Path('/opt/ka-dsh-lab/home/lab/series-deploy-backups')/('ui-'+str(time.time_ns()))
files={'writing':['client.js','bundle.js'],'reading':['ui.mjs','client.js','bundle.js'],'drawing':['ui.mjs','state.mjs','bundle.js'],'explore-together':['client.js']}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
records=[]
for name,paths in files.items():
 target=profile/'node_modules'/('dsh-'+name)
 for f in paths:
  src=source/('dsh-'+name)/f;dest=target/f
  assert src.is_file() and dest.is_file()
  old=backup/('dsh-'+name)/f;old.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dest,old)
  records.append({'plugin':name,'file':f,'before':digest(dest),'after':digest(src)})
try:
 for name,paths in files.items():
  for f in paths:
   dest=profile/'node_modules'/('dsh-'+name)/f
   shutil.copyfile(source/('dsh-'+name)/f,dest)
   assert digest(dest)==digest(source/('dsh-'+name)/f)
 subprocess.run(['systemctl','restart','ka-dsh'],check=True)
 subprocess.run(['systemctl','is-active','--quiet','ka-dsh'],check=True)
except BaseException:
 for name,paths in files.items():
  for f in paths:shutil.copyfile(backup/('dsh-'+name)/f,profile/'node_modules'/('dsh-'+name)/f)
 subprocess.run(['systemctl','restart','ka-dsh'],check=True)
 raise
(backup/'manifest.json').write_text(json.dumps(records,indent=2))
print('UI deployed, backup',backup)
