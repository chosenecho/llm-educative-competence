import base64,hashlib,json,time,urllib.request,sqlite3,subprocess
from pathlib import Path
path=Path('/mnt/d/Compute/history-language-1933.pdf');raw=path.read_bytes();ns=hashlib.sha256(b'real-book-benchmark-20261217').hexdigest()
cfg=json.loads(Path('/opt/ka-dsh-lab/home/lab/.dsh/profiles/web/pdf-index-service.json').read_text())
out=Path('/mnt/d/Compute/pdf-real-book-result.json')
def call(action,**kw):
 req=urllib.request.Request('http://127.0.0.1:18959/api',json.dumps(dict(namespace=ns,action=action,**kw)).encode(),{'Authorization':'Bearer '+cfg['token'],'Content-Type':'application/json'})
 t=time.perf_counter();v=json.load(urllib.request.urlopen(req,timeout=60));return v,round(time.perf_counter()-t,4)
start=time.perf_counter();v,elapsed=call('ingest',path=path.name,version=hashlib.sha256(raw).hexdigest(),data=base64.b64encode(raw).decode());id=v['document']['id'];samples=[]
while True:
 v,latency=call('status',id=id);d=v['document'];t=round(time.perf_counter()-start,2);samples.append({'seconds':t,'completed':d['completed'],'status':d['status'],'statusSeconds':latency})
 out.write_text(json.dumps({'namespace':ns,'document':d,'elapsedSeconds':t,'ingestSeconds':elapsed,'progress':samples},ensure_ascii=False,indent=2))
 print(t,d['status'],d['completed'],'/',d['total'],flush=True)
 if d['status']!='processing':break
 time.sleep(10)
con=sqlite3.connect('/opt/ka-library-data/'+ns+'/index.sqlite');rows=con.execute('SELECT page,text,method,error FROM pages WHERE doc=? ORDER BY page',(id,)).fetchall()
result=json.loads(out.read_text());result['pageTexts']=[dict(page=r[0],text=r[1],method=r[2],error=r[3]) for r in rows];result['queries']={}
for q in ['歷史','历史','語言','语言','中國','中国','Tibetan','殷墟','文字','甲骨']:
 v,t=call('query',id=id,query=q);result['queries'][q]={'seconds':t,**v}
result['service']=subprocess.check_output(['systemctl','show','ka-pdf-index','-p','MemoryPeak','-p','MemoryCurrent','-p','CPUUsageNSec']).decode()
out.write_text(json.dumps(result,ensure_ascii=False,indent=2));print('COMPLETE',result['elapsedSeconds'],flush=True)
