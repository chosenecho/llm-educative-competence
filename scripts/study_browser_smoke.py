"""Chromium acceptance of the synthetic study on disposable loopback servers."""
import argparse
from contextlib import contextmanager
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.run_study import build_server  # noqa: E402
from src.learning.calibration import BLIND, DIMS  # noqa: E402


@contextmanager
def site(directory, *, live, paused=False):
    with build_server(directory, live=live, cleanup_only=paused) as server:
        assert server.study.service == ("live" if live else "replay")
        thread = Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def act(page, action):
    page.click(f'body:not([aria-busy]) [data-action="{action}"]')


def login(page, url, credential):
    page.goto(url)
    page.fill("[name=token]", credential)
    page.click("#login button")


def download(page, action):
    with page.expect_download() as event:
        act(page, action)
    return event.value.path().read_bytes()


def check_clean(content, forbidden):
    if any(item in content for item in forbidden):
        raise AssertionError("Unexpected private field in projection")


def capture(page, directory, name, forbidden):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not page.locator("code, [name=token], dialog[open], #error:visible").count()
    check_clean(page.content(), forbidden)
    if directory:
        directory.mkdir(parents=True, exist_ok=True)
        page.evaluate("window.scrollTo(0,0)")
        ids = page.locator("#controls span, article.row > div:first-child b")
        original = ids.all_text_contents()
        try:
            ids.evaluate_all("nodes => nodes.forEach(n => n.textContent = '演练参与者')")
            check_clean(page.inner_text("body"), original)
            page.screenshot(path=directory / f"{name}.png", full_page=True, animations="disabled")
        finally:
            ids.evaluate_all("(nodes, ids) => nodes.forEach((n,i) => n.textContent = ids[i])", original)


QUESTION = "演练提问：两组数据的起点一样吗？"
ANSWERS = ("还需核对差异来源。", "比较两组数据及样本范围。", "建议没有排除其他解释。", "证据不足以推出因果关系。")


def assessment(user, number):
    user.check("[name=ack]")
    user.click("#open button")
    for i, answer in enumerate(ANSWERS):
        user.fill(f"[name=u{i}]", f"演练{number} · {answer}")
    if number == 1:
        # Deliver the POST, then drop only its response. The same form must be retryable.
        def lose_response(route):
            assert route.request.post_data_json["action"] == "submit"
            assert route.fetch().status == 200
            route.abort()

        user.route("**/api/study", lose_response, times=1)
        user.click("#submit button.primary")
        user.get_by_text("未能确认请求结果", exact=False).wait_for()
        assert user.input_value("[name=u3]").endswith(ANSWERS[3])
    user.click("#submit button.primary")
    act(user, "ack_feedback")


def score(bundle, forbidden):
    """Pair by role-local packet ID. Only the delayed form has a disputed score."""
    seen, files = set(), {}
    with ZipFile(BytesIO(bundle)) as outer:
        assert sorted(outer.namelist()) == ["R1.zip", "R2.zip"]
        for role in ("R1", "R2"):
            with ZipFile(BytesIO(outer.read(role + ".zip"))) as inner:
                assert sorted(inner.namelist()) == ["instructions.md", "packets.json", "ratings.json"]
                for name in inner.namelist():
                    check_clean(inner.read(name).decode(), forbidden)
                packets = json.loads(inner.read("packets.json"))
                forms = json.loads(inner.read("ratings.json"))
            assert len(packets) == len(forms) == 3
            assert all(set(p) == {"blind_packet_id", "claim", "sources", "turns"} for p in packets)
            keys = {p["blind_packet_id"]: p["turns"]["U1"] for p in packets}
            assert set(keys.values()) == {f"演练{i} · {ANSWERS[0]}" for i in (1, 2, 3)}
            assert set(keys) == {f["blind_packet_id"] for f in forms}
            assert not seen.intersection(keys)
            seen.update(keys)
            for form in forms:
                form.update(rated_at="2026-01-01T00:00:00Z",
                            blinding_verified=dict.fromkeys(BLIND, True) | {"leak_notes": None})
                for i, dim in enumerate(DIMS, 1):
                    form["dimensions"][dim].update(status="OBSERVED", score=1, turn_refs=[f"U{i}"],
                                                   source_refs=["AI"], justification="合成评分依据")
                if role == "R2" and keys[form["blind_packet_id"]].startswith("演练3"):
                    form["dimensions"][DIMS[0]]["score"] = 2
            files[role.lower()] = json.dumps(forms[::-1]).encode()
    return files, seen


def check_budget(admin, cost):
    panel = admin.locator("#budget")
    panel.get_by_text("调用 1 次，成功 1 次，费用未知 0 次", exact=False).wait_for()
    assert panel.locator("tbody td").all_inner_texts()[-3:] == [str(cost), "0", str(cost)]


def run(browser, screenshots=None, *, live=False):
    if live and screenshots:
        raise ValueError("Live runs cannot save screenshots")
    errors = []
    admin = browser.new_page(viewport={"width": 1366, "height": 900}, locale="zh-CN")
    user = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="zh-CN")

    def local(route):
        if route.request.url.startswith(url + "/"):
            route.continue_()
        else:
            errors.append("unexpected origin")
            route.abort()

    for page in (admin, user):
        page.set_default_timeout(10000)
        page.context.route("**/*", local)
        page.on("pageerror", lambda _: errors.append("page error"))

    with TemporaryDirectory(prefix="m3-browser-") as temp:
        database = Path(temp) / "study"
        with site(database, live=live) as url:
            key = (database / "admin.key").read_text()
            login(admin, url + "/admin", key)
            act(admin, "invite")
            code = admin.inner_text("code")
            forbidden = (key, code, (database / "blind.key").read_text())
            act(admin, "cancel")
            login(user, url, code)
            for name in ("adult", "consent", "risk", "contact"):
                user.check(f"[name={name}]")
            user.click("#enroll button.primary")
            assessment(user, 1)
            user.get_by_text("等待前测评分").wait_for()
            act(admin, "refresh")
            admin.click('[data-action^="review-"]')
            admin.fill("[name=score]", "7")
            admin.click('form[id^="grade-"] button')
            admin.get_by_text("协作学习", exact=False).wait_for()
            act(user, "refresh")
            act(user, "start")
            question = QUESTION
            if live:
                from src.learning.live_check import CASES
                question = CASES["direct_analysis"]
                user.select_option("#help [name=mode]", "direct_analysis")
            user.fill("[name=message]", question)
            user.click("#help button")
            reply = user.locator("article aside")
            user.locator("article aside p.muted, #error:visible").wait_for(timeout=90000 if live else 10000)
            assert reply.is_visible()
            refs = reply.locator("p.muted").inner_text().split(" · ")
            assert refs and set(refs) <= {"P1", "T1.R1", "T1.R2"}
            text = reply.evaluate("node => node.firstChild.textContent.trim()")
            assert text and (not live or all(f"[{ref}]" in text for ref in refs))
            capture(user, screenshots, "mobile-learning", forbidden)
            user.click("#end button")
            user.select_option("[name=verification]", "prompted")
            user.click("#finish button")
            assessment(user, 2)
            user.click("#book button")
            user.get_by_text("更改预约").wait_for()
            act(admin, "refresh")
            admin.select_option("[name=status]", "scheduled")
            admin.click('form[id^="follow-"] button')
            admin.locator("article b").filter(has_text="已约定").wait_for()
            capture(admin, screenshots, "desktop-followup", forbidden)
        with site(database, live=live) as url:
            login(user, url, code)
            user.get_by_text("更改预约").wait_for()
            assert not user.locator("#context").count()
            login(admin, url + "/admin", key)
            admin.locator("article b").filter(has_text="已约定").wait_for()
            admin.click('[data-action^="advance-"]')
            admin.get_by_text("窗口内", exact=False).first.wait_for()
            act(user, "refresh")
            user.select_option("[name=external_study]", "no")
            user.select_option("[name=tool_change]", "yes")
            user.click("#context button")
            assessment(user, 3)
            user.get_by_text("本次流程已结束").wait_for()
            act(admin, "refresh")
            admin.get_by_text("随访名单 · 0").wait_for()
            assert not admin.locator('form[id^="follow-"]').count()
            events = download(admin, "export").decode()
            check_clean(events, (*forbidden, question, text, *ANSWERS))
            data = json.loads(events)
            person, = data["people"]
            assert [a["phase"] for a in person["attempts"]] == ["pre", "immediate", "delayed_7d"]
            assert sum(e["action"] == "submit" for e in data["events"]) == 3
            help_event, = [e for e in data["events"] if e["action"] == "help"]
            cost = help_event["cost_micros"]
            assert help_event["success"] is True and type(cost) is int
            assert (cost > 0 if live else cost == 0)
            if live:
                check_budget(admin, cost)
            private = (*forbidden, question, text, person["pid"])
            files, ids = score(download(admin, "blind"), private)
        with site(database, live=live) as url:
            login(admin, url + "/admin", key)
            assert score(download(admin, "blind"), private) == (files, ids)
            act(admin, "analysis")
            for role, content in files.items():
                admin.fill(f"[name={role}id]", f"reader_{role}")
                admin.set_input_files(f"[name={role}]", dict(name="ratings.json", mimeType="application/json",
                                                              buffer=content))
            admin.click("#import_ratings button")
            admin.locator('[data-action="pending_cases"]').wait_for()
            pending = json.loads(download(admin, "report"))
            assert (pending["rated"], pending["pending"], pending["paired"]) == (3, 1, 0)
            act(admin, "pending_cases")
            admin.select_option(f"[name={DIMS[0]}]", "R2")
            admin.fill("[name=reviewer_id]", "judge_3")
            admin.fill("[name=reason]", "合成仲裁依据")
            admin.click("#adjudicate button")
            admin.get_by_text("已锁定 1 份仲裁。").wait_for()
            capture(admin, screenshots, "desktop-results", forbidden)
            raw = download(admin, "report").decode()
            check_clean(raw, (*private, *ids, *ANSWERS, "reader_", "judge_3", "合成评分依据", "合成仲裁依据"))
            report = json.loads(raw)
            assert (report["adjudicated"], report["pending"], report["paired"]) == (1, 0, 1)
            assert report["completeness"]["n"] == 3 and report["retention"]["n"] == 1
            group = report["groups"][person["assigned_arm"]]
            assert group["mean_change"] == 1 and group["followup_status"] == {"scheduled": 1}
            assert group["help_calls"] == 1 and group["total_cost_micros"] == cost
            assert report["human_independence_verified"] is False
        with site(database, live=live, paused=True) as url:
            admin.goto(url + "/admin")
            admin.get_by_text("管理入口已关闭", exact=False).wait_for()
            login(user, url, code)
            act(user, "exit")
            act(user, "withdraw")
            user.get_by_text("已退出研究").wait_for()
            act(user, "askDelete")
            act(user, "delete")
            user.get_by_text("研究库记录已删除").wait_for()
        with site(database, live=live) as url:
            login(user, url, code)
            user.locator("#error:visible").wait_for()
            login(admin, url + "/admin", key)
            if live:
                check_budget(admin, cost)
            assert json.loads(download(admin, "export")) == dict(mode="synthetic", deleted=1, people=[], events=[])
            act(admin, "analysis")
            final = json.loads(download(admin, "report"))
            assert final["deleted"] == final["enrolled"] == 1
            assert all(final[k] == 0 for k in ("submitted", "rated", "pending", "adjudicated", "paired"))
            assert final["agreement"] is None
    assert not errors
    return cost


def main():
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--screenshots", type=Path)
    options.add_argument("--live", action="store_true", help="One synthetic gateway question. May incur charges.")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without Python optimization to enable acceptance assertions")
    try:
        with sync_playwright() as engine:
            browser = engine.chromium.launch()
            try:
                cost = run(browser, args.screenshots, live=args.live)
                version = browser.version
            finally:
                browser.close()
    except Exception:
        if args.live:
            sys.exit("Synthetic browser check failed. A request may have been billed. No automatic retries.")
        raise
    if args.live:
        print(cost)
    else:
        print(f"PASS Chromium {version} · synthetic replay · 3 submissions · 1 pair · 1 erasure")


if __name__ == "__main__":
    main()
