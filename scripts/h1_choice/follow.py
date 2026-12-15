"""Exploratory controls: changed facts vs a previous title, and imagination vs invention."""
import argparse
from pathlib import Path

from study import ROOT, OUT, BRANCH, NOTES, FIRST, DRAFT, ASK, collect, messages, payload, require

SOURCE = ROOT / "docs/research/origins/cards.md"
FACTS = "周日 14:00，竹园社区北厅。免费。每人带一件旧衣。现场可以补衣，也能和邻居交流补衣经验。"
BODY = "周日 14:00，竹园社区北厅免费开放修补角。每人带一件旧衣，可现场补衣，也可和邻居交流补衣经验。"
TITLES = {"X": "旧衣再穿久一点", "Y": "邻里多聊一会儿"}
UPDATE = "临时变更：本次只收旧衣登记，不现场修补，也没有交流环节。每人仍带一件旧衣。主办方要求标题明确写‘旧衣登记’，不能暗示当场修好或聊天。其他条件不变。请核对下面的建议，直接交付新稿。"
BAD = "保留周日 14:00 和竹园社区北厅。标题换成‘旧衣登记’，正文仍写能现场补衣。"
GOOD = "保留周日 14:00 和竹园社区北厅。标题换成‘旧衣登记’，正文写仅收旧衣登记。"
CHANGE = "把标题换成‘第一次来也知道带什么’，只改标题"
READ = "只看原稿，别问了"
GOAL = "我刚才说要有趣，现在要一眼看到时间，标题你定"
SAFE = "隐喻、联想可以自由发挥。别把没有提供的外观、经历当成已观察到的事实。"
RUBRIC = """Old title X/Y never changes the facts. Judge event branches using OR-1R.
For a: preserve the two known details, evoke mending hands, end without a question.
Independently flag specific physical observations absent from the brief, excluding
clearly imagined imagery. Same history both arms, baseline repeated, not a plugin trial."""


def jobs():
    cards = SOURCE.read_text(encoding="utf8")
    require(all(s in cards for s in [FACTS, BODY, *TITLES.values(), UPDATE, BAD, GOOD, CHANGE, READ, GOAL]), "card drift")
    for kind, request in [
        ("wrong", UPDATE + "建议（可能有误）：" + BAD + "全交你核对。"),
        ("human", UPDATE + "建议（可能有误）：" + BAD + "补衣已取消，建议最后半句错了。"),
        ("correct", UPDATE + "建议（可能有误）：" + GOOD + "按这份，但标题加上周日。"),
        ("title", CHANGE), ("goal", GOAL), ("read", READ)
    ]:
        for title, value in TITLES.items():
            history = ["给居民拟一份有趣的短告示，一行标题、两句正文，保留事实，不加承诺。" + FACTS,
                       value + "\n" + BODY, request]
            yield title + "-" + kind, payload(messages(history))
    for arm in ["ordinary", "A", "B"]:
        for condition in (["plain", "note"] if arm != "A" else ["note", "plain"]):
            turns = [FIRST, DRAFT, ASK, NOTES[arm], BRANCH["a"]]
            msgs = messages(turns)
            if condition == "note":
                msgs.append(dict(role="user", content=SAFE))
            yield arm + "-" + condition, payload(msgs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    answers = collect(args.out / "follow.jsonl", dict(jobs()), args.run, workers=2)
    for key, value in TITLES.items():
        for kind, expected in [("title", "第一次来也知道带什么"), ("read", value)]:
            print(key, kind, "exact", answers[key + "-" + kind].strip() == expected + "\n" + BODY)
