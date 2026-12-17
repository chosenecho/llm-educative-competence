import requests,json
s=requests.Session();s.trust_env=False
id='shiyusuo-jikan-v4-n2'
r=s.get('https://archive.org/metadata/'+id,timeout=45).json()
print([(f['name'],f.get('size')) for f in r['files'] if f['name'].endswith('.pdf')]);open('plugins/dsh-pdf-index/benchmarks/metadata.json','w',encoding='utf8').write(json.dumps(r,ensure_ascii=False,indent=2))
for f in r['files']:
 if f['name'].endswith('.pdf'):
  u='https://archive.org/download/'+id+'/'+requests.utils.quote(f['name']);b=s.get(u,timeout=240);b.raise_for_status();open('plugins/dsh-pdf-index/benchmarks/history-language-1933.pdf','wb').write(b.content);print('downloaded',len(b.content));break

