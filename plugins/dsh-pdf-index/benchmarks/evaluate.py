import json,re,unicodedata
from pathlib import Path
root=Path('plugins/dsh-pdf-index/benchmarks')
d=json.loads((root/'result.json').read_text(encoding='utf8'));texts={p['page']:p['text'] for p in d['pageTexts']}
ground=[(10,'words undergo marked or even radical changes in connected speech'),(30,'A blend of these two verbs gives us the forms actually found in Tibetan'),(45,'春秋莊公十年經冬十月齊師滅譚譚子奔莒'),(60,'以上拉雜地解釋好多了要知仔細還是看看下列的譯文'),(75,'救病雷神普化天尊'),(90,'陔南山館詩文集') ]
def clean(s):return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if c.isalnum())
def substring_distance(a,b):
 prev=[0]*(len(b)+1)
 for i,x in enumerate(a,1):
  cur=[i]
  for j,y in enumerate(b,1):cur.append(min(cur[-1]+1,prev[j]+1,prev[j-1]+(x!=y)))
  prev=cur
 return min(prev)
checks=[]
for n,s in ground:
 a=clean(s);b=clean(texts[n]);dist=substring_distance(a,b);checks.append(dict(page=n,reference=s,characters=len(a),editDistance=dist,cer=round(dist/len(a),4),exactSubstring=a in b))
report={'note':'Six predetermined short excerpts, normalized case/punctuation; minimum edit distance to OCR substring. Not whole-book accuracy.','checks':checks,'weightedCER':sum(x['editDistance'] for x in checks)/sum(x['characters'] for x in checks)}
(root/'quality.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(report,ensure_ascii=False,indent=2))
for n in [45,60,75,90,110]:
 (root/f'ocr-page-{n}.txt').write_text(texts[n],encoding='utf8')
