import requests,re,json,hashlib
from pathlib import Path
url='https://upload.wikimedia.org/wikipedia/commons/0/07/NLC511-13051298-65063_%E5%90%B6%E5%96%8A.pdf'
u=url
p=Path('plugins/dsh-pdf-index/benchmarks/nahan-1947.pdf')
b=requests.get(u,timeout=180);b.raise_for_status();p.write_bytes(b.content)
import pymupdf
d=pymupdf.open(p);counts=[len(x.get_text().strip()) for x in d]
meta=dict(source=url,download=u,bytes=p.stat().st_size,sha256=hashlib.sha256(b.content).hexdigest(),pages=len(d),textPages=sum(x>0 for x in counts))
Path('plugins/dsh-pdf-index/benchmarks/source.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8');print(meta)
for n in [10,30,70,110,150,190]:d[n-1].get_pixmap().save(f'plugins/dsh-pdf-index/benchmarks/page-{n}.png')


