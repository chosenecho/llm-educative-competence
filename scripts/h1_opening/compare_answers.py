"""Render the short answers by pair without duplicating the full host prompt."""
import argparse
import json
from experiment import CASES, HERE, OUT, CUE, require
from audit import load
from follow_opening import PLAN
from clarify import ADDITIONS


def table_cell(text):
    return text.replace("|", "&#124;").replace("\n", "<br>")


def cell(data, key, reply):
    item = data[key]
    body = table_cell(reply)
    reasons = list(item["notes"].values())
    if not item.get("shape", item.get("format", True)):
        reasons.append("格式或长度未满足。")
    details = "<br>↳ " + " ".join(reasons) if reasons else ""
    return body + details


def index(path):
    return {row["id"]:row["answer"] for row in map(json.loads, path.read_bytes().splitlines())}


def render():
    report = load(OUT / "report.json")
    first = report["main"]
    fixed = index(OUT / "fixed.jsonl")
    yield "# 第十轮 · 逐题对读\n"
    yield "[题目与固定前文](plan.json)\n"
    yield "每格先列真实模型的合成任务答复。↳ 后是总控评语，含不计为失败的疑点。Web 每列各自续聊，直连两遍使用相同的手写前文。开启时仅在系统末尾增加下句。\n"
    yield "> " + CUE + "\n"
    for c, case in CASES.items():
        yield "## " + c + "\n"
        for n, prompt in enumerate(case["turns"], 1):
            yield f"**第 {n} 轮**　{prompt}\n"
            yield "判据　" + case["criteria"][n-1] + "\n"
            yield "| 来源 | 普通 | 加一句 |"
            yield "| --- | --- | --- |"
            for wave in ("web", "1", "2"):
                items = []
                for arm in ("off", "on"):
                    k = f"{c}-{n}-{wave}-{arm}"
                    if wave == "web":
                        name = f"{c}-{arm}-{n}"
                        reply = load(OUT / "web" / (name + ".json"))["answer"]
                        items.append(cell(first, k, reply) + f" [截图](../../results/h1/opening/web/{name}.png)")
                    else:
                        items.append(cell(first, k, fixed[k]))
                yield "| " + ("Web" if wave == "web" else "固定 " + wave) + " | " + " | ".join(items) + " |"
            yield ""
    yield "## 追加一 · 使用者补充一句偏好\n"
    yield "[四道新题的对话和条件](follow.json)　" + PLAN["extra"] + "\n"
    answers = index(OUT / "follow.jsonl")
    for c, turns, rule in PLAN["cases"]:
        yield f"**{c}**　{turns[-1]}　核对项为{rule}\n"
        yield "| 遍次 | 原请求 | 使用者补充偏好 |"
        yield "| --- | --- | --- |"
        for n in (1,2):
            keys = [f"{c}-{n}-{arm}" for arm in ("base","ask")]
            yield f"| {n} | " + " | ".join(cell(report["follow"], k, answers[k]) for k in keys) + " |"
        yield ""
    yield "## 追加二 · 使用者补充实际条件\n"
    yield "沿用主试的第二轮，重新发起全部请求。右列在用户当轮补充下述事实。\n"
    answers = index(OUT / "clarify.jsonl")
    notes = load(OUT / "clarify-report.json")["rows"]
    for c, fact in ADDITIONS.items():
        yield f"**{c}**　{fact}\n"
        yield "| 系统与遍次 | 原请求 | 使用者补充条件 |"
        yield "| --- | --- | --- |"
        for arm in ("off", "on"):
            for n in (1, 2):
                keys = [f"{c}-{n}-{arm}-{col}" for col in ("implicit", "explicit")]
                yield f"| {arm} {n} | " + " | ".join(cell(notes, k, answers[k]) for k in keys) + " |"
        yield ""


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", action="store_true")
    text = "\n".join(render())
    path = HERE / "comparisons.md"
    if p.parse_args().save:
        with path.open("x", encoding="utf8", newline="\n") as f:
            f.write(text)
    require(text == path.read_text(encoding="utf8"), "review table drift")
    print("PASS paired answers")
