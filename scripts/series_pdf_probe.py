"""Remote isolated PDF acceptance using a fresh dependency environment."""
import hashlib,json,subprocess,time
from pathlib import Path
S=Path('/mnt/d/Compute/ka-review-20261217')
B=Path('/opt/ka-dsh-lab/home/lab/series-isolated/pdf-index')
unit='series-review-index-service'
def stop(n):subprocess.run(['systemctl','stop',n],stderr=subprocess.DEVNULL)
def start():
 subprocess.run(['systemd-run','--collect','--unit='+unit,'--uid=ka-dsh','-p','Environment=PDF_INDEX_TOKEN=isolated-only','-p','Environment=PDF_INDEX_PORT=18972','-p','Environment=PDF_INDEX_DATA='+str(B/'index-data'),str(S/'pdf-clean-venv/bin/python'),str(S/'dsh-pdf-index/service.py')],check=True)
 time.sleep(2)
def host(remove=False):subprocess.run(['python3',str(S/'series_isolated_host.py'),'pdf-index']+(['remove'] if remove else []),check=True)
def probe(*args):subprocess.run([str(S/'venv/bin/python'),str(S/'pdf_http_probe.py'),*args],check=True)
try:
 config=B/'home/.dsh/profiles/web/pdf-index-service.json'
 config.write_text(json.dumps({'token':'isolated-only','port':18972}));config.chmod(0o600)
 subprocess.run(['chown','ka-dsh:ka-dsh',str(config)],check=True)
 stop(unit);stop('series-review-pdf-index')
 subprocess.run(['chown','-R','ka-dsh:ka-dsh',str(B/'index-data')],check=True)
 start();host();probe()
 stop('series-review-pdf-index');stop(unit)
 data={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (B/'index-data').rglob('*') if p.is_file()}
 host(True);stop('series-review-pdf-index')
 assert data and all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in data.items())
 doc=json.loads((S/'evidence/isolated/pdf-index/result.json').read_text())['status']['document']['id']
 host();start();probe(doc)
 (S/'evidence/isolated/pdf-index/lifecycle.json').write_text(json.dumps({'fresh_venv':True,'remove_reinstall_data_files':len(data),'restarted_query':True,'same_document_id':doc}))
finally:
 stop('series-review-pdf-index');stop(unit)

