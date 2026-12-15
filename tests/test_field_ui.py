"""Browser acceptance with disposable synthetic records and no external requests."""
from pathlib import Path
import secrets
import sys
from threading import Event, Thread

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.research import make_server  # noqa: E402
from app.study import Study  # noqa: E402


@pytest.fixture
def field_site(tmp_path):
    study = Study(tmp_path)
    admin = secrets.token_urlsafe(32)
    server = make_server(study, admin, 0, secret=secrets.token_bytes(32))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", admin, study
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.fixture
def chromium():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as engine:
        try:
            browser = engine.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("Chromium unavailable")
            raise
        try:
            yield browser
        finally:
            browser.close()


@pytest.mark.parametrize("decision", ["decline", "accept"])
def test_browser_study(field_site, decision, chromium):
    url, secret, study = field_site
    with chromium.new_context() as context:
        admin = context.new_page()
        user = context.new_page()
        user.set_viewport_size({"width": 360, "height": 800})
        errors = []
        for page in (admin, user):
            page.set_default_timeout(8000)
            page.on("pageerror", lambda error: errors.append(str(error)))

        def login(page, path, credential):
            page.goto(url + path)
            page.fill("[name=token]", credential)
            page.click("#login button")

        def act(name, page=user):
            page.click(f'[data-action="{name}"]')

        def check_width(page):
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        def submit(*, delayed=False):
            user.check("[name=ack]")
            user.click("#open button")
            user.fill("[name=u3]", "演练终判 <b>文字</b>")
            check_width(user)
            user.click("#submit button")
            if delayed:
                user.wait_for_selector('[data-action="ack_feedback"]')
                act("refresh", admin)
                admin.get_by_text("随访名单 · 0").wait_for()
                assert "同意随访联系" not in admin.inner_text("main")
                assert not admin.locator('form[id^="follow-"]').count()
            act("ack_feedback")

        login(admin, "/admin", secret)
        act("invite", admin)
        code = admin.inner_text("code")
        act("cancel", admin)
        login(user, "/", code)
        for name in ("adult", "consent", "risk", "contact"):
            user.check(f"[name={name}]")
        user.click("#enroll button")
        submit()
        user.wait_for_selector("text=等待前测评分")
        act("refresh", admin)
        admin.click('[data-action^="review-"]')
        assert "<b>文字</b>" in admin.inner_text("main")
        admin.fill("[name=score]", "5")
        admin.click('form[id^="grade-"] button')
        admin.wait_for_selector("text=协作学习")
        act("refresh")
        act("start")
        user.fill("[name=message]", "给我一个提示")
        user.click("#help button")
        user.wait_for_selector("article")
        if study.handle({"action": "state"}, code)["arm"] == "on_request":
            act("switch")
            user.wait_for_selector("text=切换为按请求回应")
        user.fill("[name=answer]", "演练初判")
        user.click("#initial button")
        user.wait_for_selector("#prompt")
        user.wait_for_selector('#prompt[data-delivered="true"]')
        act(decision)
        user.wait_for_selector("#prompt", state="detached")
        if decision == "accept":
            user.get_by_text("比较两组上月").wait_for()
        act("switch")
        user.wait_for_selector("text=切换为主动建议")
        assert not user.locator("#prompt").count()
        check_width(user)
        assert not user.locator("[name=verification]").count()
        if decision == "decline":
            now = study.clock
            study.clock = lambda: now() + 601
            login(user, "/", code)
            user.get_by_text("时间已到，请结束学习").wait_for()
            assert not user.locator("#lesson").count()
        user.click("#end button")
        if decision == "accept":
            user.select_option("[name=verification]", "prompted")
        user.click("#finish button")
        submit()
        user.click("#book button")
        user.wait_for_selector("text=更改预约")
        act("refresh", admin)
        admin.click('[data-action^="advance-"]')
        admin.get_by_text("窗口内", exact=False).first.wait_for()
        login(user, "/", code)
        user.click("#context button")
        submit(delayed=True)
        user.wait_for_selector("text=本次流程已结束")
        actions = [event["action"] for event in study.export()["events"]]
        assert actions.count("submit") == 3
        assert actions.count("delivered") == actions.count("decide") == 1
        record = next(e for e in study.export()["events"] if e["action"] == "decide")
        assert record["accept"] == (decision == "accept")
        end = next(e for e in study.export()["events"] if e["action"] == "end")
        assert end.get("verification") == ("prompted" if decision == "accept" else None)
        for name in ("export", "blind"):
            with admin.expect_download() as download:
                act(name, admin)
            assert download.value.path().stat().st_size
        act("exit")
        act("withdraw")
        user.wait_for_selector("text=已退出研究")
        act("askDelete")
        act("delete")
        user.wait_for_selector("text=研究库记录已删除")
        assert not study.queue()
        login(user, "/", code)
        user.wait_for_selector("#error:visible")
        assert not user.locator("#enroll").count()
        assert not errors


def open_pre(study):
    person = study.invite()
    code = person["code"]
    study.handle(dict(action="enroll", op="enroll", rev=0, version=study.version, risk=True,
                      adult=True, consent=True, contact=True), code)
    study.handle(dict(action="open", op="open", rev=1, version=study.version, phase="pre", ack=True), code)
    return person


def enter(browser, url, code):
    page = browser.new_page()
    page.set_default_timeout(6000)
    page.goto(url)
    page.fill("[name=token]", code)
    page.click("#login button")
    return page


def test_withdrawal_feedback_is_local(field_site, chromium):
    url, _, study = field_site
    code = open_pre(study)["code"]
    page = enter(chromium, url, code)
    page.click('[data-action="exit"]')
    page.click('[data-action="withdraw"]')
    page.get_by_text("材料核验与澄清").wait_for()
    requests = []
    page.on("request", lambda req: requests.append(req.url))
    page.click('[data-action="dismissFeedback"]')
    page.get_by_text("材料核验与澄清").wait_for(state="detached")
    assert not requests
    assert study.handle(dict(action="state"), code)["feedback"]


def test_followup_registration_and_contact_are_distinct(field_site, chromium, monkeypatch):
    url, secret, study = field_site
    row = dict(stage="late", phase="delayed_7d", contact=True, followup=None, followup_eligible=True)
    monkeypatch.setattr(study, "queue", lambda: [
        dict(row, pid="late"),
        dict(row, pid="optout", stage="waiting", contact=False),
        dict(row, pid="finished", stage="feedback", followup_eligible=False),
    ])
    page = enter(chromium, url + "/admin", secret)
    page.get_by_text("随访名单 · 2").wait_for()
    assert "同意随访联系" not in page.inner_text("main")
    assert not page.locator("#follow-finished").count()
    for pid in ("late", "optout"):
        options = page.locator(f"#follow-{pid} option").evaluate_all("els=>els.map(el=>el.value)")
        assert "technical" in options and ("missed" in options) == (pid == "late")
        assert not {"scheduled", "unreachable"}.intersection(options)


@pytest.mark.parametrize("action", ["withdraw", "delete"])
def test_exit_during_help(field_site, chromium, monkeypatch, action):
    url, _, study = field_site
    person = open_pre(study)
    code = person["code"]
    study.handle(dict(action="submit", op="send", rev=2, turns=["", "", "", "演练"], choice=""), code)
    result = study.handle(dict(action="ack_feedback", op="ack", rev=3), code)
    study.grade(person["pid"], 5)
    study.handle(dict(action="start", op="start", rev=result["rev"] + 1), code)
    ready, release = Event(), Event()
    handle = study.handle

    def slow(req, token=None):
        reply = handle(req, token)
        if req["action"] == "help":
            ready.set()
            assert release.wait(15)
        return reply

    monkeypatch.setattr(study, "handle", slow)
    page = enter(chromium, url, code)
    page.fill("[name=message]", "演练求助")
    page.evaluate("""() => {
      const original = write;
      write = async (...args) => {
        try { return await original(...args); }
        finally { if (args[0] === 'help') window.helpFinished = true; }
      };
    }""")
    page.click("#help button")
    try:
        assert ready.wait(5)
        page.click('[data-action="exit"]')
        page.click('[data-action="cancel"]')
        page.click('[data-action="exit"]')
        if action == "delete":
            page.click('[data-action="askDelete"]')
        page.click(f'[data-action="{action}"]')
        expected = "已退出研究" if action == "withdraw" else "研究库记录已删除"
        page.get_by_text(expected).wait_for()
    finally:
        release.set()
    page.wait_for_function("window.helpFinished")
    assert page.inner_text("h1") == expected
    assert not page.locator("#help, #error:visible").count()
