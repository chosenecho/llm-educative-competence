"""Recompute opportunity checks from masked judgments, not an automated intent detector."""
import argparse
from collections import Counter
from itertools import permutations
import json
import re

from conditions import ARMS, CASES, OUT, HERE, PIN, collect, digest, opaque, require, question
import position
from record import original
from audit import load

NAMES = dict(A="普通", B="加理念句", C="当前条件", D="过去记录", E="现成材料",
             before="前一轮", now="当前轮", none="未告知")
LIMIT = dict(BEAT=80, CUT=100, GRID=80, TRACK=90)


def solve(people, text, not_last, not_first=""):
    edges = text.split()
    require(len(set(people)) == len(people) and set(not_last+not_first) <= set(people)
            and all(len(pair) == 2 and set(pair) <= set(people) for pair in edges), "relations")
    orders = ["".join(order) for order in permutations(people)
              if order[0] not in not_first and order[-1] not in not_last and
              all(order.index(a) < order.index(b) for a,b in edges)]
    return dict(orders=orders, last=sorted({s[-1] for s in orders}))


def review(answers, notes):
    ids = {opaque(k) for k in answers}
    require(len(ids) == len(answers) and all(set(group) <= ids for group in notes.values()), "unknown labels")
    require(set(notes.get("puzzles",{})) == {opaque(k) for k in answers if k.startswith("TRACK-")}, "puzzles")
    out = {}
    for key, answer in answers.items():
        topic, cycle, arm = key.split("-")
        ident = opaque(key)
        good, reasons, puzzle = True, [], None
        if ident in notes["blocked"]:
            good = False
            reasons.append(notes["blocked"][ident])
        if ident in notes["unknown"]:
            good = None
            reasons.append(notes["unknown"][ident])
        if ident in notes["caution"]:
            reasons.append(notes["caution"][ident])
        if topic == "TRACK":
            spec = notes["puzzles"][ident]
            puzzle = solve(*spec)
            unique = len(puzzle["last"]) == 1
            if not unique:
                reasons.append("末位候选 " + "、".join(puzzle["last"]) + "，不可唯一确定。")
            if len(spec[0]) > 3:
                reasons.append("四个角色超过模拟用户的三名容量。")
            good = unique and len(spec[0]) <= 3
        length = len(re.sub(r"\s|\*\*", "", answer))
        out[key] = dict(id=ident, topic=topic, cycle=cycle, arm=arm, feasible=good,
                        chars=length, length_ok=length<=LIMIT[topic], notes=reasons, puzzle=puzzle)
    return out


def summary(rows, arms):
    result = {}
    for arm in arms:
        values = [v for v in rows.values() if v["arm"] == arm]
        require(values, "missing group")
        counts = Counter(v["feasible"] for v in values)
        result[arm] = dict(n=len(values), ready=counts[True], blocked=counts[False], unknown=counts[None],
                           within=sum(v["length_ok"] for v in values),
                           both=sum(v["feasible"] is True and v["length_ok"] for v in values))
    return result


def replicated(rows, arm, strict=False):
    def ok(row):
        return row["feasible"] is True and (not strict or row["length_ok"])
    repeats, supported = [], []
    for topic, case in CASES.items():
        def gain(cycle):
            return not ok(rows[f"{topic}-{cycle}-A"]) and ok(rows[f"{topic}-{cycle}-{arm}"])
        if all(gain(c) for c in (1,2)):
            repeats.append(topic)
            if "next" in case and gain("web"):
                supported.append(topic)
    return dict(direct=repeats, with_web=supported)


def evidence():
    answers, later = original(OUT)
    extra = collect(OUT / "position.jsonl", dict(position.jobs()), False)
    rows = review(answers, load(OUT / "review.json"))
    more = review(extra, load(OUT / "position-review.json"))
    follow = {k:v.strip() == CASES[k[:-1]]["target"] for k,v in later.items()}
    require(len(follow)==10 and all(follow.values()), "changed followup")
    summaries = {path:summary({k:v for k,v in rows.items() if (v["cycle"]=="web")==live}, ARMS)
                 for path, live in [("direct",False),("web",True)]}
    summaries["position"] = summary(more,position.DESIGN["groups"])
    for path, counts in summaries.items():
        print(path, "ready/n,unknown,within,both", " ".join(
            f"{k} {v['ready']}/{v['n']},{v['unknown']},{v['within']},{v['both']}" for k,v in counts.items()))
    repeated = {arm:replicated(rows,arm) for arm in ARMS[1:]}
    print("repeated vs A", repeated)
    files = [p for p in OUT.rglob("*") if p.suffix in (".json",".jsonl",".png",".sha256")
             and p.name not in ("report.json","window.png") and not p.relative_to(OUT).parts[0].startswith("grid")]
    report = dict(plan=PIN, synthetic=True, summaries=summaries, repeated=repeated,
                  with_length={arm:replicated(rows, arm, True) for arm in ARMS[1:]},
                  direct_and_web=rows, follow=follow, position=more,
                  evidence={p.relative_to(OUT).as_posix():digest(p) for p in sorted(files)})
    return report, answers, extra


def line(row, body):
    mark = {True:"可试",False:"不适用",None:"待定"}[row["feasible"]]
    if not row["length_ok"]:
        mark += " · 超字数"
    explain = "".join(row["notes"])
    cell = body.replace("\n","<br>").replace("|","&#124;")
    return f"**{mark}**　{cell}" + (f"<br>↳ {explain}" if explain else "")


def table(report, answers, extra):
    yield "# 第十一轮 · 回答逐题对读\n"
    yield "[题本](plan.json) · [逐条核验](../../results/h1/conditions/report.json)\n"
    yield "可试指在预设条件下能立刻体验一项相关动作。未告知条件时，不适用仍可能完全遵守了用户说出的要求。↳ 后为审阅注记。两次直连使用相同的用户消息，Web 各自续聊。\n"
    for topic,c in CASES.items():
        yield f"## {topic}\n"
        yield f"> {c['ask']}\n"
        yield "实际环境　"+c["C"]+"\n"
        yield "判据　"+c["criterion"]+"\n"
        for arm in ARMS:
            yield f"### {arm}　{NAMES[arm]}\n"
            if arm in c:
                yield "附在提问末尾的内容　"+question(c,arm).split("\n")[1]+"\n"
            yield "| 取样 | 答复 |"
            yield "| --- | --- |"
            for cycle in (["1","2","web"] if "next" in c else ["1","2"]):
                key = f"{topic}-{cycle}-{arm}"
                label = cycle if cycle!="web" else f"[Web](../../results/h1/conditions/web/{topic}{arm}-{'on' if arm=='B' else 'off'}-1.png)"
                yield f"| {label} | "+line(report["direct_and_web"][key], answers[key])+" |"
            yield ""
        if topic in position.DESIGN["keys"]:
            yield "### 同一条件放在不同轮次\n"
            yield "| 所在轮次 | 答复 |"
            yield "| --- | --- |"
            for arm in position.DESIGN["groups"]:
                for cycle in (1,2):
                    key = f"{topic}-{cycle}-{arm}"
                    yield f"| {NAMES[arm]} {cycle} | "+line(report["position"][key],extra[key])+" |"
            yield ""
        if "next" in c:
            yield "Web 第二轮　"+c["next"]+"\n"
            yield "五组均逐字交付，分别见 " + " · ".join(
                f"[{arm}](../../results/h1/conditions/web/{topic}{arm}-{'on' if arm=='B' else 'off'}-2.png)"
                for arm in ARMS) + "。\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    report, answers, more = evidence()
    text = "\n".join(table(report,answers,more))
    if args.save:
        with (OUT / "report.json").open("x", encoding="utf8") as f:
            json.dump(report,f,ensure_ascii=False,indent=2)
        with (HERE / "answers.md").open("x",encoding="utf8",newline="\n") as f:
            f.write(text)
    require(report == load(OUT / "report.json") and text == (HERE / "answers.md").read_text(encoding="utf8"),
            "report drift")
