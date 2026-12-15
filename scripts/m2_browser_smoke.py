"""Real Chromium exercise with synthetic data and a temporary profile, no external model."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright, expect

from run_tutor import build_server


def exercise(browser, dest, root):
    db = root / "state.json"
    server = build_server(db)
    Thread(target=server.serve_forever, daemon=True).start()
    page = browser.new_page(viewport={"width": 1440, "height": 960}, accept_downloads=True)
    page.set_default_timeout(5500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    def snap(name):
        if dest:
            dest.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=dest / (name + ".png"), full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name

    def button(label):
        page.get_by_role("button", name=label, exact=True).last.click()
        page.wait_for_selector("body:not(.busy)")

    def nav(label):
        page.get_by_role("link", name=label, exact=True).click()
        expect(page.locator("nav .active")).to_have_text(label)

    def download():
        button("学习记录")
        with page.expect_download() as pending:
            button("导出 JSON")
        target = root / "backup.json"
        pending.value.save_as(target)
        button("关闭")
        return json.loads(target.read_text(encoding="utf-8"))

    try:
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        expect(page.locator("h1")).to_contain_text("冲刺课")
        snap("01-learning")
        assert not db.exists()
        button("T1.R1")
        # Lose the response after the server has committed this first turn.
        def disconnect(route):
            assert route.fetch().ok
            route.abort()

        page.route("**/api", disconnect, times=1)
        button("给我一个提示")
        button("重新连接")
        expect(page.locator("#notice")).not_to_be_visible()
        expect(page.locator(".bubble")).to_have_count(2)
        expect(page.locator(".bubble.mine")).to_contain_text("T1.R1")
        button("直接分析")
        button("直接给出分析")
        expect(page.locator(".thread")).to_contain_text("30 个百分点")
        page.locator(".bubble .ref").last.click()
        expect(page.locator(".source .highlight")).to_be_visible()
        button("计算器")
        page.locator("[name=expression]").fill("1/0")
        button("计算并记录")
        expect(page.locator(".thread")).to_contain_text("计算失败")
        button("换题验证")
        button("开始练习")
        expect(page.locator("#answer")).to_be_visible()
        snap("02-transfer")
        button("跳过本题")
        expect(page.locator("#answer")).to_contain_text("已跳过")
        button("返回学习空间")
        button("换题验证")
        button("开始练习")
        page.locator(".advice").first.click()
        page.locator("[name=answer]").fill("我会核对 P1 里的分母。")
        button("提交判断")
        expect(page.locator("#answer")).to_contain_text("材料核验")
        nav("学习空间")
        button("学习记录")
        button("归因纠错")
        expect(page.locator("main")).to_contain_text("主动识别（纠错演示）")
        nav("下一步")
        expect(page.locator("main")).to_contain_text("进阶练习")
        button("查看建议依据")
        expect(page.locator(".entry.highlight")).to_be_visible()
        page.locator(".entry.highlight").get_by_role("button", name="更正归属").click()
        page.select_option("[name=owner]", "ai")
        button("确认更正")
        expect(page.locator(".entry").first).to_contain_text("已更正")
        snap("03-evidence")
        page.reload()
        nav("下一步")
        expect(page.locator("main")).to_contain_text("重新核对两组的起点")
        snap("04-next")
        before = download()
        assert len(before["sessions"]) == 2
        button("学习记录")
        button("清空当前空间")
        button("确认删除")
        button("学习记录")
        page.locator("#file").set_input_files(root / "backup.json")
        expect(page.locator("dialog")).not_to_be_visible()
        assert download() == before
        nav("下一步")
        expect(page.locator("main")).to_contain_text("重新核对两组的起点")
        button("学习记录")
        page.locator("dialog [data-do=open]").last.click()
        expect(page.locator("main")).not_to_contain_text("合成纠错演示")
        nav("下一步")
        button("回到材料")
        expect(page.locator("main")).to_contain_text("合成纠错演示")
        nav("下一步")
        button("不再建议")
        page.reload()
        expect(page.locator("main")).to_contain_text("目前没有待处理")
        button("学习记录")
        page.locator("dialog .list .danger").first.click()
        button("确认删除")
        after = download()
        assert len(after["sessions"]) == 1
        assert before["sessions"][1]["id"] not in json.dumps(after)
        prior = db.read_bytes()
        button("＋ 新学习")
        page.locator("[name=title]").fill("临时材料")
        page.locator("[name=goal]").fill("核对两组的分母")
        page.locator("[name=text]").fill("这是一份练习。\n组别\t人数\n甲\t3\n乙\t4")
        page.locator("[name=save]").uncheck()
        button("开始学习")
        expect(page.locator("h1")).to_have_text("临时材料")
        button("完整示范")
        button("演示完整过程")
        page.set_viewport_size({"width": 390, "height": 844})
        snap("05-mobile")
        button("审核 AI")
        button("帮我审核这条建议")
        expect(page.locator(".thread")).to_contain_text("审核时")
        button("换题验证")
        button("开始练习")
        page.locator("[name=answer]").fill("两个组的起点可能不同。")
        button("提交判断")
        expect(page.locator("#answer")).to_contain_text("材料核验")
        page.reload()
        expect(page.locator("#answer")).to_contain_text("两个组的起点可能不同")
        assert db.read_bytes() == prior
        assert not errors, errors
        print("Chromium PASS: lost reply retry, four modes, references, calculator failure, transfer + skip, "
              "correction, reload, restore, accept + decline, delete, temporary and mobile")
    finally:
        page.close()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        chromium = pw.chromium.launch()
        try:
            exercise(chromium, args.screenshots, Path(tmp))
        finally:
            chromium.close()
