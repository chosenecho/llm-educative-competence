import json,tarfile,subprocess
from pathlib import Path
p=Path('plugins/dsh-reading')
with tarfile.open(p/'deploy.tar','w') as t:
 for name in ['package.json','cordis.patch.yml','index.mjs','core.mjs','bookmarks.mjs','context.mjs','bundle.js','pdf.worker.mjs','PDFJS-LICENSE']:
  t.add(p/name,arcname=name)
subprocess.run(['scp',str(p/'deploy.tar'),'pc-gpu:D:/Compute/reading-deploy.tar'],check=True)
subprocess.run(['scp',str(p/'reading-demo.pdf'),'pc-gpu:D:/Compute/reading-demo.pdf'],check=True)
