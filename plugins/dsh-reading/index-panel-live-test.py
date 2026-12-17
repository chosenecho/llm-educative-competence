import subprocess
from playwright.sync_api import sync_playwright
log=subprocess.check_output(['ssh','pc-gpu','wsl.exe','-u','root','--','tail','-c','50000','/var/log/ka-dsh-web.log']).decode()
token=log.split('token=')[-1].split()[0]
with sync_playwright() as p:
 b=p.chromium.launch();page=b.new_page(viewport={'width':1550,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto('http://127.0.0.1:18958/?token='+token);page.wait_for_timeout(2500)
 page.get_by_role('button',name='新建会话',exact=True).last.click();page.wait_for_timeout(700)
 page.get_by_role('button',name='打开右侧边栏',exact=True).click();page.get_by_role('button',name='阅读',exact=True).click();page.wait_for_timeout(400)
 rd=page.get_by_role('region',name='PDF 阅读器');rd.get_by_role('button',name='更多操作',exact=True).click();rd.get_by_role('button',name='打开文件',exact=True).click()
 rd.get_by_role('textbox',name='PDF 路径').fill('reading-longbook-demo.pdf');rd.get_by_role('button',name='打开 PDF',exact=True).click();page.wait_for_timeout(1500)
 rd.get_by_role('button',name='搜索',exact=True).click();rd.get_by_role('textbox',name='搜索关键词').fill('elopement');rd.get_by_role('button',name='查找',exact=True).click()
 page.wait_for_timeout(3000);print(rd.inner_text());assert '索引文字页' in rd.inner_text();assert '第 250 页' in rd.inner_text();rd.get_by_role('button',name='第 250 页',exact=False).click();page.wait_for_timeout(700);assert rd.get_by_role('textbox',name='页码',exact=True).input_value()=='250';assert not errors,errors;page.route('**/ka-pdf-index',lambda route:route.abort());rd.get_by_role('textbox',name='搜索关键词').fill('elopement');rd.get_by_role('button',name='查找',exact=True).click();page.wait_for_timeout(3000);assert '索引不可用，已改用局部搜索' in rd.inner_text();assert '200 / 365' in rd.inner_text();page.screenshot(path='plugins/dsh-reading/index-panel-live.png');b.close()
