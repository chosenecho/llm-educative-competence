import sys,json
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright
n=sys.argv[1];base=Path('/opt/ka-dsh-lab/home/lab/series-isolated')/n;out=Path('/mnt/d/Compute/ka-review-20261217/evidence/isolated')/n
with sync_playwright() as p:
 b=p.chromium.launch();q=b.new_page(viewport={'width':1440,'height':900});t=(base/'logs/web.log').read_text().split('18970/?token=')[-1].split()[0];q.goto('http://127.0.0.1:18970/?token='+t,wait_until='networkidle');q.wait_for_timeout(600)
 if q.get_by_text('Continue',exact=True).count():q.get_by_text('Continue',exact=True).click();q.wait_for_timeout(400)
 q.get_by_role('button',name='新建会话',exact=True).last.click();q.wait_for_timeout(500)
 jobs=[];results={}
 endpoint={'writing':'ka-writing','drawing':'dsh-drawing','reading':'ka-reading'}[n]
 def intercept(r):
  data=r.request.post_data_json
  if data.get('action')=='poll' and jobs:r.fulfill(json=jobs.pop(0))
  elif data.get('action')=='ack' and data.get('id','').startswith('fixture-'):results[data['id']]=data['result'];r.fulfill(json={})
  else:r.continue_()
 q.route('**/'+endpoint,intercept)
 def job(action,turn=None,**args):
  key='fixture-'+uuid4().hex;jobs.append(dict(id=key,turn=turn or {},args=dict(action=action,**args)))
  for _ in range(100):
   q.wait_for_timeout(100)
   if key in results:return results.pop(key)
  raise AssertionError('tool timed out '+action)
 if n=='writing':
  # Synthetic running state, no model submission. The UI/file protocol stays real.
  source=(Path('/mnt/d/Compute/ka-review-20261217/dsh-writing/bundle.js')).read_text()
  assert 'if(!running)' in source
  q.route('**/*',lambda r:r.fulfill(status=200,content_type='text/javascript',body=source.replace('if(!running)', 'if (false)')) if 'dsh-writing' in r.request.url and ('client' in r.request.url or 'bundle' in r.request.url) else r.fallback())
  q.reload(wait_until='networkidle');q.wait_for_timeout(600)
  result=job('create',path='scripted-'+uuid4().hex+'.md',text='模拟工具创建并展示。');assert result.get('success'),result
  editor=q.get_by_role('textbox',name='写作正文');editor.wait_for();assert editor.inner_text()=='模拟工具创建并展示。'
  state=job('state');assert state['visible'] and state['saved'],state
  file=base/'home'/state['path']
  changed=job('replace',target=state['documentTarget'],text='改写正文')
  assert changed['success'] and editor.inner_text()=='改写正文' and file.read_text().strip()=='改写正文',changed
  assert job('undo')['success'] and file.read_text().strip()=='模拟工具创建并展示。'
  assert not q.get_by_role('textbox',name='写作正文').is_hidden()
  assert file.read_text().strip()=='模拟工具创建并展示。'
  target=job('find',query='模拟工具创建并展示。')['target']
  editor.fill('手改标题\n人工修改的正文')
  changed=job('replace',target=target,text='AI修改正文')
  assert changed['success'],changed
  assert editor.inner_text()=='AI修改正文'
  assert job('undo')['success']
  assert editor.inner_text()=='手改标题\n人工修改的正文'
  def fail_save(r):
   if r.request.post_data_json.get('action')=='save':r.fulfill(json={'error':'测试保存失败'})
   else:r.fallback()
  q.route('**/ka-writing',fail_save)
  editor.fill('关闭前未保存草稿')
  failed=job('close')
  assert not failed['success'] and editor.is_visible(),failed
  assert editor.inner_text()=='关闭前未保存草稿'
  q.unroute('**/ka-writing',fail_save)
  assert job('close')['success']
  editor.wait_for(state='hidden')
  assert file.read_text()=='关闭前未保存草稿'
  stale=job('replace',target=target,text='关闭后不应写入')
  assert not stale['success'] and file.read_text()=='关闭前未保存草稿'
  assert editor.is_hidden()
 elif n=='reading':
  result=job('open',path='reading-demo.pdf',page=1);assert result.get('success'),result
  q.get_by_role('img',name='PDF 第 1 页',exact=True).wait_for()
  result=job('navigate',page=2);assert result['page']==2,result
  q.get_by_role('img',name='PDF 第 2 页',exact=True).wait_for()
  result=job('close');assert result.get('success'),result
  q.get_by_role('img',name='PDF 第 2 页',exact=True).wait_for(state='hidden')
 else:
  result=job('open',path=next((base/'home').glob('*.svg')).name);assert result.get('success'),result
  q.get_by_role('img',name='绘画画布').wait_for();state=job('state');assert state.get('success'),state
  result=job('close');assert result.get('success'),result
  q.get_by_role('img',name='绘画画布').wait_for(state='hidden')
 print(n,'scripted tool UI PASS');(out/'scripted-tool.json').write_text(json.dumps({'pass':True,'note':'mock tool job, actual UI and file IO'}));b.close()




