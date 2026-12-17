"""Paid-model-free Harness acceptance runner.

Use --self-test for offline checks. Use --run-browser only with an existing
lab tunnel. It never starts a tunnel, deploys, restarts, submits chat, or
prints the login URL. Browser evidence is written outside the repository.
"""
import argparse
import json
import re
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
READ_ACTIONS = {"load", "view", "poll", "bookmark"}
HOST_ACTIONS = {"/api/settings/describe", "/api/dynamicCordisRunner/syncInspectManifest", "/api/dynamicCordisRunner/inventory", "/api/models/catalog", "/api/credentials/describe", "/api/web/listProviders", "/api/agentPresets/list", "/api/deviceHub/reportBrowserDetails", "/api/deviceHub/reportRecognition", "/api/remoteConnection/status", "/api/session/list", "/api/permissionPresets/catalog", "/api/session/create", "/api/llm/listProviders", "/api/llm/listConfigurableProviders", "/api/schedule/catalog", "/api/commands/list", "/api/skills/list", "/api/session/projections"}

def redact(value):
    return re.sub(r'(?i)(token[=\s:]+)[^\s&"<>]+', r'\1[REDACTED]', str(value))

def allowed_request(url, method, body=None):
    target = urlsplit(url)
    if target.scheme not in {"http", "https"} or target.hostname != "127.0.0.1" or target.port != 18958:
        return False
    if re.search(r"(?i)(completions|responses|generate|/messages|/send|/inbox)", target.path):
        return False
    if method in {"GET", "HEAD"}:
        return True
    if method == "POST" and target.path in HOST_ACTIONS: return True
    return method == "POST" and target.path == "/ka-reading" and isinstance(body, dict) and body.get("action") in READ_ACTIONS

def verify(page, report, out):
    from playwright.sync_api import expect
    page.set_default_timeout(12000)
    rd = page.get_by_role("region", name="PDF 阅读器", exact=True)
    jump = rd.get_by_role("textbox", name="页码", exact=True)
    def button(name): return rd.get_by_role("button", name=name, exact=True)
    def check(name, fn):
        row = {"name": name, "status": "running"}; report["checks"].append(row); print(name,flush=True); (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8"); start = time.monotonic()
        try:
            fn(); row["status"] = "passed"
        except Exception as exc:
            row.update(status="failed", error=redact(exc)); page.screenshot(path=str(out/"failure.png")); (out/"failure-ui.txt").write_text(page.locator("body").inner_text(),encoding="utf8"); raise
        finally:
            row["seconds"] = round(time.monotonic() - start, 2)
            (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    def open_reader():
        page.get_by_role("button",name="新建会话",exact=True).last.wait_for(timeout=15000)
        if rd.is_visible(): return
        entry = page.get_by_role("button", name=re.compile(r"^阅读(?:\s|$|.*PDF)"))
        if not entry.count() or not entry.first.is_visible():
            page.wait_for_timeout(1800)
            if rd.is_visible(): return
            page.get_by_role("button", name=re.compile("打开右侧边栏|展开右侧边栏|新标签页")).first.click()
        if rd.is_visible(): return
        entry.first.click(); expect(rd).to_be_visible()
    def goto(n):
        if button("清除提示").count(): button("清除提示").click()
        jump.fill(str(n)); jump.press("Enter"); expect(jump).to_have_value(str(n))
        expect(rd.get_by_role("img", name=f"PDF 第 {n} 页", exact=True)).to_be_visible()
        expect(rd.get_by_role("status")).to_contain_text(f"第 {n} 页")
    def open_pdf():
        button("更多操作").click(); button("打开文件").click(); rd.get_by_role("textbox", name="PDF 路径", exact=True).fill("reading-demo.pdf"); button("打开 PDF").click()
        expect(jump).to_be_enabled(); goto(1)
        page.wait_for_function("""() => { const c=document.querySelector('.rd canvas'); return c && c.width>0 && c.height>0 }""")
    check("sidebar entry", open_reader); check("open reading-demo.pdf and rendered canvas", open_pdf)
    def navigation():
        button("下一页").click(); expect(rd.get_by_role("img", name="PDF 第 2 页", exact=True)).to_be_visible(); button("上一页").click()
        for invalid in ["99", "0", "-1", "abc", "", "1.5"]:
            jump.fill(invalid); jump.press("Tab"); expect(rd.get_by_role("img", name="PDF 第 1 页", exact=True)).to_be_visible(); jump.fill(invalid); jump.press("Enter"); expect(rd.get_by_role("img", name="PDF 第 1 页", exact=True)).to_be_visible()
        goto(3); expect(button("下一页")).to_be_disabled(); goto(1); expect(button("上一页")).to_be_disabled()
    check("page buttons, invalid blur and Enter, valid Enter", navigation)
    def zoom():
        def modes():
            select=rd.get_by_role("combobox",name="页面缩放",exact=True)
            for mode in ["width","page","actual"]: select.select_option(mode); expect(select).to_have_value(mode)
            select.select_option("width")
        if rd.get_by_role("combobox",name="页面缩放",exact=True).count(): modes()
        else:
            button("更多操作").click()
            select=page.get_by_role("combobox",name="页面缩放",exact=True)
            for mode in ["width","page","actual"]: select.select_option(mode); expect(select).to_have_value(mode)
            page.keyboard.press("Escape")
        canvas=rd.get_by_role("img",name="PDF 第 1 页",exact=True); before=canvas.evaluate("e=>e.getBoundingClientRect().width")
        if not button("放大").is_visible(): button("更多操作").click()
        button("放大").click(); page.wait_for_function("w=>document.querySelector('.rd canvas').getBoundingClientRect().width>w",arg=before); button("缩小").click()
        rd.get_by_role("combobox",name="页面缩放",exact=True).select_option("width")
        if page.get_by_role("dialog",name="更多操作",exact=True).count(): page.keyboard.press("Escape")
    check("fit width, whole page, 100 percent and zoom", zoom)
    def outline():
        button("目录").click(); rd.get_by_role("button", name=re.compile("The Ferry and the Bridge")).click(); expect(rd.get_by_role("img", name="PDF 第 2 页", exact=True)).to_be_visible(); button("关闭面板").click()
    check("outline navigation", outline)
    def search():
        button("搜索").click(); rd.get_by_role("textbox", name="搜索关键词", exact=True).fill("bridge"); button("查找").click(); expect(rd).to_contain_text("已检查 3 / 3 页"); rd.get_by_role("button", name=re.compile(r"^第 2 页")).click(); expect(rd.get_by_role("img", name="PDF 第 2 页", exact=True)).to_be_visible(); button("关闭面板").click()
    check("bridge search and result navigation", search)
    title = "P01-" + uuid4().hex[:12]
    def bookmarks():
        button("书签").click(); button("新增书签").click(); rd.get_by_role("textbox", name="书签标题", exact=True).fill(title); rd.get_by_role("textbox", name="书签备注", exact=True).fill("Synthetic browser acceptance"); button("保存书签").click()
        item = rd.locator("article").filter(has=page.get_by_role("button",name=title + " · 第 2 页",exact=True)); expect(item).to_be_visible(); item.get_by_role("button",name=re.compile("书签更多操作")).click(); page.get_by_role("button",name="编辑",exact=True).click(); rd.get_by_role("textbox", name="书签标题", exact=True).fill(title + "-edited"); button("保存书签").click()
        item = rd.locator("article").filter(has=page.get_by_role("button",name=title + "-edited · 第 2 页",exact=True)); expect(item).to_be_visible(); item.get_by_role("button",name=re.compile("书签更多操作")).click(); page.get_by_role("button", name="删除", exact=True).click(); expect(item).to_have_count(0); button("撤销删除").click(); expect(item).to_be_visible(); item.get_by_role("button",name=re.compile("书签更多操作")).click(); page.get_by_role("button", name="删除", exact=True).click(); expect(item).to_have_count(0); button("关闭面板").click()
    check("bookmark create edit delete undo and cleanup", bookmarks)
    def reference():
        goto(3); editor = page.get_by_role("textbox", name=re.compile("描述你想要构建"));
        if not editor.count(): editor = page.locator("[contenteditable=true]").last
        before = editor.evaluate("e=>e.value ?? e.innerText"); assert not before.strip(), "Expected empty synthetic composer"
        button("引用当前页").click(); page.wait_for_function("""() => [...document.querySelectorAll('textarea,input,[contenteditable=true]')].some(e=>(e.value||e.innerText||'').includes('阅读引用') || (e.parentElement.innerText||'').includes('第 3 页'))""")
        body = editor.locator("xpath=..").inner_text() + editor.evaluate("e=>e.value ?? e.innerText"); assert "阅读引用" in body or "第 3 页" in body; button("上一页").click(); assert "第 3 页" in editor.locator("xpath=..").inner_text() or '"pages":[3]' in editor.evaluate("e=>e.value ?? e.innerText")
    check("reference visible in unsent composer and frozen after navigation", reference)
    def narrow():
        constraint=page.add_style_tag(content=".rd{width:320px!important;max-width:320px!important;min-width:0!important}")
        rd.evaluate("e=>{e.dataset.p01Style=e.getAttribute('style')||'';e.style.width='320px';e.style.maxWidth='320px'}")
        try:
            for name in ["搜索", "目录", "书签", "打开文件"]:
                if name=="打开文件": button("更多操作").click()
                trigger=button(name); trigger.click(); expect(rd.get_by_label("阅读辅助面板",exact=True)).to_be_visible(); metrics=rd.evaluate("""e=>({width:e.clientWidth,overflow:e.scrollWidth-e.clientWidth,bad:[...e.querySelectorAll('button,input,select,aside,[role=toolbar]')].filter(x=>{const r=x.getBoundingClientRect(),p=e.getBoundingClientRect();return r.width>0&&(r.left<p.left-2||r.right>p.right+2)}).map(x=>x.getAttribute('aria-label')||x.tagName)})"""); assert metrics["width"]<=322 and metrics["overflow"]<=2 and not metrics["bad"], metrics; page.screenshot(path=str(out/(name+"-320.png"))); page.keyboard.press("Escape"); expect(rd.get_by_label("阅读辅助面板",exact=True)).to_have_count(0)
                expect(button("更多操作") if name=="打开文件" else trigger).to_be_focused()
        finally:
            constraint.evaluate("e=>e.remove()")
            rd.evaluate("e=>{e.setAttribute('style',e.dataset.p01Style);delete e.dataset.p01Style}")
    check("320px panels no overflow and Escape restores focus", narrow)
    def restore():
        goto(2); page.reload(wait_until='domcontentloaded',timeout=20000); open_reader(); expect(rd.get_by_role("img", name="PDF 第 2 页", exact=True)).to_be_visible(); page.get_by_role("button", name="收起右侧边栏", exact=True).click(); expect(rd).not_to_be_visible(); open_reader(); expect(rd.get_by_role("img", name="PDF 第 2 页", exact=True)).to_be_visible()
    check("reload restores saved page", restore); check("no pageerror or blocked requests", lambda: _assert_clean(report))

def _assert_clean(report):
    assert not report["pageerrors"], report["pageerrors"]; assert not report["blocked"], report["blocked"]

def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("--run-browser",action="store_true"); parser.add_argument("--self-test",action="store_true"); parser.add_argument("--host",default="pc-gpu"); parser.add_argument("--output",type=Path); args=parser.parse_args()
    if args.self_test:
        cases=[("POST","/ka-reading",{"action":"load"},True),("POST","/ka-reading",{"action":"poll"},True),("POST","/ka-reading",{"action":"bookmark"},True),("POST","/ka-reading",{"action":"view"},True),("POST","/ka-reading",{"action":"ack"},False),("POST","/api/session/send",{},False),("GET","/v1/chat/completions",None,False),("DELETE","/anything",None,False)]
        for method,path,body,expected in cases: assert allowed_request("http://127.0.0.1:18958"+path,method,body)==expected
        assert not allowed_request("http://example.com","GET") and not allowed_request("http://127.0.0.1:3425/v1/models","GET"); assert "secret" not in redact("token=secret"); print("PASS offline request guard and redaction"); return 0
    if not args.run_browser: parser.print_help(); return 0
    out=(args.output or Path(tempfile.mkdtemp(prefix="reading-p01-"))).resolve()
    if out==ROOT or ROOT in out.parents: parser.error("--output must be outside the repository")
    out.mkdir(parents=True,exist_ok=True)
    report={"evidence":"actual Harness browser, no model","runtime_model":None,"checks":[],"pageerrors":[],"blocked":[],"status":"failed","limits":["No natural-language model acceptance","Web only","Existing tests cover incomplete search and document-as-data instruction"]}
    (out/"report.json").write_text(json.dumps(report),encoding="utf8")
    print("initializing",flush=True)
    try:
        sys.path.insert(0,str(ROOT)); from scripts.dsh_lab import open as lab; from playwright.sync_api import sync_playwright
        if not lab.existing_tunnel(args.host): raise RuntimeError("Existing lab tunnel required, no tunnel started")
        with sync_playwright() as pw:
            print("launch browser",flush=True); browser=pw.chromium.launch(timeout=20000); print("create context",flush=True); context=browser.new_context(viewport={"width":1550,"height":1000},service_workers="block"); context.add_init_script("""(() => { const send=WebSocket.prototype.send; WebSocket.prototype.send=function(data){if(typeof data==='string' && /completions|generate|inbox|sendMessage|chat.send|message.send/i.test(data))throw Error('Model submission blocked by acceptance'); return send.call(this,data)} })()""")
            def intercept(route):
                req=route.request
                try: body=req.post_data_json if req.method=="POST" else None
                except Exception: body=None
                if req.method=="POST" and urlsplit(req.url).path in {"/ka-writing","/dsh-drawing"}: route.fulfill(json={})
                elif req.method=="POST" and urlsplit(req.url).path in {"/ka-reading"} and isinstance(body,dict) and body.get("action")=="poll": route.fulfill(json={})
                elif allowed_request(req.url,req.method,body): route.continue_()
                else: report["blocked"].append({"method":req.method,"path":redact(urlsplit(req.url).path)}); route.abort("blockedbyclient")
            print("register routing",flush=True); context.route("**/*",intercept); page=context.new_page(); print("get login",flush=True); page.on("pageerror",lambda err: report["pageerrors"].append(redact(err))); login=lab.login_url(args.host); print("navigate",flush=True); page.goto(login,wait_until='domcontentloaded',timeout=20000); page.evaluate("history.replaceState(null,'',location.pathname)"); print("verify",flush=True); verify(page,report,out); page.screenshot(path=str(out/"final.png")); report["status"]="passed"; browser.close()
    except Exception as exc: report["error"]=redact(exc); print(redact(exc),flush=True)
    finally:
        if 'browser' in locals():
            try: browser.close()
            except Exception: pass
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8"); print(json.dumps({"status":report["status"],"report":str(out/"report.json")},ensure_ascii=False)); return 0 if report["status"]=="passed" else 1

if __name__=="__main__": raise SystemExit(main())
