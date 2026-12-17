import json,time,shutil,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
base=Path('/opt/ka-dsh-lab/home/lab/series-isolated/pdf-index')
if not (base/'home/reading-demo.pdf').exists():shutil.copy2('/opt/ka-dsh-lab/work/reading-demo.pdf',base/'home/reading-demo.pdf')
sid=next((base/'home/.dsh/sessions').rglob('session.v4.jsonl.zstd')).parent.name
with sync_playwright() as p:
 b=p.chromium.launch();q=b.new_page();t=(base/'logs/web.log').read_text().split('18970/?token=')[-1].split()[0];q.goto('http://127.0.0.1:18970/?token='+t,wait_until='networkidle');q.wait_for_timeout(600)
 def call(a): return q.evaluate("""async a=>{const r=await fetch('/ka-pdf-index',{method:'POST',headers:{'Content-Type':'application/json','X-KA-Reading':'1'},body:JSON.stringify(a)});return r.json()}""",dict(sessionId=sid,**a))
 doc=sys.argv[1] if len(sys.argv)>1 else call({'action':'ingest','path':'reading-demo.pdf'})['document']['id']
 for _ in range(30):
  r=call({'action':'status','id':doc})
  if r['document']['status']!='processing':break
  time.sleep(.2)
 assert r['document']['status']=='ready',r
 result=call({'action':'query','id':doc,'query':'bridge'});assert result.get('candidates'),result
 repeat=call({'action':'ingest','path':'reading-demo.pdf'})
 assert repeat['reused'] and repeat['document']['id']==doc,repeat
 assert 'error' in call({'action':'ingest','path':'../x.pdf'})
 print('PDF standalone PASS',result)
 Path('/mnt/d/Compute/ka-review-20261217/evidence/isolated/pdf-index/result.json').parent.mkdir(exist_ok=True)
 Path('/mnt/d/Compute/ka-review-20261217/evidence/isolated/pdf-index/result.json').write_text(json.dumps({'status':r,'query':result,'reused':True}))
 b.close()
