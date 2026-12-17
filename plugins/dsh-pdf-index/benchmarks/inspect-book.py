import pymupdf,json,hashlib
from pathlib import Path
p=Path('plugins/dsh-pdf-index/benchmarks/history-language-1933.pdf');d=pymupdf.open(p);v={'pages':len(d),'textPages':sum(bool(x.get_text().strip()) for x in d),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source':'https://archive.org/details/shiyusuo-jikan-v4-n2'};print(v);Path('plugins/dsh-pdf-index/benchmarks/source.json').write_text(json.dumps(v,indent=2),encoding='utf8')
for n in [1,10,30,60,90,120,150,180]:
 if n<=len(d):d[n-1].get_pixmap().save(f'plugins/dsh-pdf-index/benchmarks/page-{n}.png')

