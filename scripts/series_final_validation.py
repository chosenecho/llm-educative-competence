from pathlib import Path
import hashlib,json,subprocess
S=Path('/mnt/d/Compute/ka-review-20261217');out=S/'evidence/isolated'
names=['writing','reading','drawing','explore','pdf-index']
def hashes():return {str(p.relative_to(S)):hashlib.sha256(p.read_bytes()).hexdigest() for n in names for p in (S/('dsh-'+n)).iterdir() if p.is_file() and p.suffix in ['.mjs','.js','.json','.yml','.py','.txt']}
before=hashes()
commands=[['/opt/ka-dsh-lab/node/bin/node','--test']+[str(p) for n in names for p in sorted((S/('dsh-'+n)).glob('*.test.mjs'))],[str(S/'pdf-clean-venv/bin/python'),'-m','unittest','discover','-s',str(S/'dsh-pdf-index'),'-p','test_service.py']]
for i,cmd in enumerate(commands):
 r=subprocess.run(cmd,capture_output=True,text=True);(out/('final-tests-'+str(i)+'.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,r.stdout+r.stderr
assert hashes()==before,'snapshot changed during tests'
(out/'snapshot.json').write_text(json.dumps({'sha256':before,'commands':commands,'pass':True},indent=2))
print('final snapshot PASS')

