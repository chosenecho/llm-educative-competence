import base64,hashlib,json,time,urllib.request
from pathlib import Path
ns=hashlib.sha256(b'real-book-benchmark-20261217').hexdigest();cfg=json.loads(Path('/opt/ka-dsh-lab/home/lab/.dsh/profiles/web/pdf-index-service.json').read_text());d=json.loads(Path('/mnt/d/Compute/pdf-real-book-result.json').read_text())['document'];out={}
for q,n in [('春秋',45),('生命',60),('雷神',75),('陔南',90),('Tibetan',30),('speech',10),('speech',10),('语言',None),('語言',None),('不存在的測試詞彙甲乙丙',None)]:
 req=urllib.request.Request('http://127.0.0.1:18959/api',json.dumps(dict(namespace=ns,action='query',id=d['id'],query=q)).encode(),{'Authorization':'Bearer '+cfg['token'],'Content-Type':'application/json'});start=time.perf_counter();v=json.load(urllib.request.urlopen(req,timeout=30));hits=v['candidates'];out[q]={'expectedPage':n,'latencyMs':round((time.perf_counter()-start)*1000,2),'hitPages':[h['page'] for h in hits],'expectedInTop10':n in [h['page'] for h in hits] if n else None,'candidates':hits}
Path('/mnt/d/Compute/pdf-real-book-queries.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps({q:{k:v for k,v in r.items() if k!='candidates'} for q,r in out.items()},ensure_ascii=False))
