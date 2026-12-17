import requests,json,hashlib,pymupdf
from pathlib import Path
s=requests.Session();s.trust_env=False
root=Path(__file__).parent
id="1976-dbe-4b-4f-0eab-8c-2d-972ee-811258840921-annas-archive"
m=s.get("https://archive.org/metadata/"+id,timeout=60).json()
(root/"metadata.json").write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding="utf8")
files=[f for f in m.get("files",[]) if f["name"].endswith(".pdf")]
print([(f["name"],f.get("size"),f.get("format")) for f in files],flush=True)
f=files[0];r=s.get("https://archive.org/download/"+id+"/"+requests.utils.quote(f["name"]),timeout=180);r.raise_for_status()
p=root/"nahan-1976.pdf";p.write_bytes(r.content)
d=pymupdf.open(p);counts=[len(page.get_text().strip()) for page in d]
source=dict(source="https://archive.org/details/"+id,file=f["name"],bytes=len(r.content),sha256=hashlib.sha256(r.content).hexdigest(),pages=len(d),textPages=sum(bool(x) for x in counts))
(root/"source.json").write_text(json.dumps(source,ensure_ascii=False,indent=2),encoding="utf8");print(source,flush=True)
for n in [1,5,15,30,60,90,120,150]:
 if n<=len(d):d[n-1].get_pixmap(matrix=pymupdf.Matrix(1.2,1.2)).save(root/("page-%s.png"%n))
