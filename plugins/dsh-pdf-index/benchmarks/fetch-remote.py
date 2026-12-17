import hashlib,requests
from urllib.parse import quote
name='NCL-004650979 吶喊.pdf'.replace(' ','_');h=hashlib.md5(name.encode()).hexdigest();u=f'https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{quote(name)}'
print(u)
r=requests.get(u,timeout=90,proxies={'https':'http://127.0.0.1:17891'});print(r.status_code,len(r.content))
if r.ok:open('/mnt/d/Compute/nahan-1947.pdf','wb').write(r.content)
