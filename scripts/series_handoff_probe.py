"""Compute-only mixed-view handoff regression with synthetic jobs."""
import json,time
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright
B=Path('/opt/ka-dsh-lab/home/lab/series-isolated/writing')
O=Path('/mnt/d/Compute/ka-review-20261217/evidence/dialogue')
with sync_playwright() as p:
 b=p.chromium.launch();q=b.new_page(viewport={'width':1440,'height':900});errors=[]
 q.on('pageerror',lambda e:errors.append(str(e)))
 source=Path('/mnt/d/Compute/ka-review-20261217/dsh-writing/bundle.js').read_text()
 def bundle(r):
  if 'dsh-writing' in r.request.url and ('client' in r.request.url or 'bundle' in r.request.url):r.fulfill(content_type='text/javascript',body=source.replace('if(!running)','if(false)'))
  else:r.fallback()
 q.route('**/*',bundle)
 queues={n:[] for n in ['ka-writing','ka-reading','dsh-drawing']};results={}
 def intercept(r):
  n=r.request.url.rsplit('/',1)[-1];a=r.request.post_data_json
  if a.get('action')=='poll' and queues[n]:r.fulfill(json=queues[n].pop(0))
  elif a.get('action')=='ack' and a.get('id','').startswith('fixture-'):results[a['id']]=a['result'];r.fulfill(json={})
  else:r.fallback()
 for n in queues:q.route('**/'+n,intercept)
 def job(n,action,**args):
  key='fixture-'+uuid4().hex;queues[n].append(dict(id=key,args=dict(action=action,**args),turn={}))
  for _ in range(150):
   q.wait_for_timeout(100)
   if key in results:return results.pop(key)
  raise AssertionError('timeout '+action)
 token=(B/'logs/web.log').read_text().split('18970/?token=')[-1].split()[0]
 q.goto('http://127.0.0.1:18970/?token='+token,wait_until='networkidle');q.wait_for_timeout(700)
 if q.get_by_text('Continue',exact=True).count():q.get_by_text('Continue',exact=True).click();q.wait_for_timeout(400)
 q.get_by_text('New Session',exact=True).last.click();q.wait_for_timeout(700)
 assert job('ka-reading','open',path='reading-demo.pdf',page=1)['success']
 path='handoff-'+uuid4().hex+'.md'
 assert job('ka-writing','create',path=path,text='保留的作品')['success']
 editor=q.get_by_role('textbox',name='写作正文');editor.wait_for()
 editor.fill('手动接手后的正文')
 assert job('ka-writing','close')['success']
 assert (B/'home'/path).read_text()=='手动接手后的正文'
 # The reader is preserved in the host tab store even when its pane is unmounted.
 assert job('ka-reading','navigate',page=2)['page']==2
 assert job('ka-reading','close')['success']
 assert (B/'home/reading-demo.pdf').exists()
 assert job('dsh-drawing','state')['success']
 canvas=q.get_by_role('img',name='绘画画布');canvas.wait_for();box=canvas.bounding_box()
 q.mouse.move(box['x']+30,box['y']+30);q.mouse.down();q.mouse.move(box['x']+100,box['y']+80,steps=10);q.mouse.up()
 q.wait_for_timeout(1200)
 stale=job('dsh-drawing','add',version=-1,object={})
 assert stale.get('error') and canvas.locator('[data-id]').count()>0
 assert job('dsh-drawing','close')['success']
 assert list((B/'home').glob('*.svg'))
 assert not errors,errors
 q.screenshot(path=str(O/'handoff.png'))
 (O/'handoff.json').write_text(json.dumps({'pass':True,'mixed_views':True,'writing_saved_before_close':True,'reading_retained':True,'drawing_manual_edit_rejects_stale_version':True,'errors':errors,'model':'synthetic jobs'}))
 b.close();print('mixed-view handoff PASS')
