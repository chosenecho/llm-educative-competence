import json,subprocess,time,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
SOURCE=Path('/mnt/d/Compute/ka-review-20261217');BASE=Path('/opt/ka-dsh-lab/home/lab/series-isolated')
import sqlite3
from contextlib import closing
def profiles(root):
 db=root/'home/.dsh/explore-together/profiles.sqlite'
 with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as conn:
  rows=conn.execute('SELECT id,name,since,generation FROM profiles ORDER BY id').fetchall()
  assert rows
  return rows
results={}
def host(n,remove=False):
 subprocess.run(['python3',str(SOURCE/'series_isolated_host.py'),n]+(['remove'] if remove else []),check=True)
def stop(n):subprocess.run(['systemctl','stop','series-review-'+n],check=True)
for n in ['writing','reading','drawing','explore-together']:
 subprocess.run(['systemctl','stop','series-review-'+n],stderr=subprocess.DEVNULL)
 root=BASE/n
 if n=='explore-together':before=profiles(root)
 files=list((root/'home').glob('*.md'))+list((root/'home').glob('*.svg'))+list((root/'home').glob('*.pdf'))
 hashes={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
 host(n,True)
 with sync_playwright() as p:
  b=p.chromium.launch();q=b.new_page();t=(root/'logs/web.log').read_text().split('18970/?token=')[-1].split()[0];q.goto('http://127.0.0.1:18970/?token='+t,wait_until='networkidle');q.wait_for_timeout(700)
  if q.get_by_text('Continue',exact=True).count():q.get_by_text('Continue',exact=True).click();q.wait_for_timeout(500)
  assert q.get_by_text('New Session',exact=True).count()
  assert q.locator('[data-module-id="dsh-'+n+'"]').count()==0
  b.close()
 stop(n);assert all(hashlib.sha256(Path(f).read_bytes()).hexdigest()==h for f,h in hashes.items())
 host(n);stop(n);assert all(hashlib.sha256(Path(f).read_bytes()).hexdigest()==h for f,h in hashes.items())
 results[n]={'remove_reinstall_preserves_artifacts':len(hashes),'host_without_plugin':True}
 if n=='explore-together':
  assert before==profiles(root)
  results[n]['profiles_preserved']=len(before)
 else:assert hashes
print(json.dumps(results));(SOURCE/'evidence/isolated/lifecycle.json').write_text(json.dumps(results,indent=2))
