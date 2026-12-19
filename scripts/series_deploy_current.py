import shutil, subprocess, time
from pathlib import Path

source=Path('/mnt/d/Compute/ka-review-20261217')
profile=Path('/opt/ka-dsh-lab/home/lab/.dsh/profiles/web')
backup=Path('/opt/ka-dsh-lab/home/lab/series-deploy-backups')/str(time.time_ns())
names=['writing','reading','drawing','explore-together']
backup.mkdir(parents=True)
for name in names:
    target=profile/'node_modules'/('dsh-'+name)
    shutil.copytree(target,backup/target.name,symlinks=True)
for name in names:
    src=source/('dsh-'+name); dest=profile/'node_modules'/('dsh-'+name)
    for f in src.iterdir():
        if f.is_file() and (f.suffix in {'.mjs','.js','.json','.yml','.py','.txt'} or f.name=='PDFJS-LICENSE'):
            shutil.copy2(f,dest/f.name)
    if name == 'reading':
        subprocess.run(['npm', 'ci', '--omit=dev', '--ignore-scripts', '--no-audit', '--no-fund'], cwd=dest, check=True)
    if (src/'skill').is_dir():
        shutil.copytree(src/'skill',dest/'skill',dirs_exist_ok=True)
    subprocess.run(['chown','-R','ka-dsh:ka-dsh',str(dest)],check=True)
subprocess.run(['systemctl','restart','ka-dsh'],check=True)
for service in ['ka-dsh']:
    subprocess.run(['systemctl','is-active','--quiet',service],check=True)
print('deployed; backup',backup)
