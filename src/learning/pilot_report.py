"""Offline W7 rehearsal. Only scripted, fixed-advice data enter this report."""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import mean, quantiles

from .protocol_v1 import (
    ADVICE_VALIDITY_LABELS, CRITICAL_ERROR_MAP, PHASES, RUBRIC_DIMENSIONS,
    RUBRIC_DIMENSION_LABELS, load_json, score_attempt,
)

from .pilot import ARMS, DAY, Pilot
from .rotation import resolve_advice

BLIND = "BLIND_REJECTION_OF_VALID_AI"
ERRORS = (*CRITICAL_ERROR_MAP.values(), BLIND)


def rehearse() -> list[dict]:
    """Run one complete rotation through the pilot. Supplement with scripted ratings and surveys."""
    pilot = Pilot(seed=42)
    extra = []
    for i in range(12):
        pid = pilot.enroll(f"enroll{i}", consent=True)

        def act(action, at, **data):
            return pilot.act(pid, f"{pid}-{action}-{at}", action, at, **data)

        def observe(action, at, **data):
            extra.append(dict(event_id=f"{pid}-{action}-{at}", pid=pid, action=action, at=at, **data))

        def submit(at, scores):
            answer = "模拟核对组间差异，仍需比较起点。" if scores[2] else "模拟未核验即判断。"
            act("submit", at, score=sum(scores), choice="建议 A", answer=answer)
            event = pilot.events[-1]
            # The scripted rater codes one explicit decision per task, including a rejection.
            accurate = event["validity"] == "accurate"
            observe("rating", at, source=event["event_id"], actual_response=answer,
                    tool_condition="ai_fixed_advice", rubric_scores=dict(zip(RUBRIC_DIMENSIONS, scores)),
                    adopted=accurate if scores[2] else not accurate, checked=bool(scores[2]))

        act("open", 0, phase="pre", ack=True)
        submit(90, [1, 1, 1, 0] if i % 2 else [2, 2, 1, 1])
        arm = pilot.events[-1]["arm"]
        offered = act("initial", 100)["offered"]
        if offered:
            act("decide", 110, accept=i % 3 != 0)
        if i in (1, 5):
            act("switch", 120, arm=ARMS[1 - ARMS.index(arm)])
        act("charge", 130, cents=2 + i)
        act("help", 140, mode="guided_hints", message="请给一条提示。")
        wait = i % 5
        observe("practice", 180, active_seconds=80 - wait, wait_seconds=wait,
                disturbance=i % 4 if offered else 0,
                verification=("prompted" if offered else "spontaneous") if i % 3 else "none",
                invoked_count=2, succeeded_count=1 + i % 2, verified_correct_count=i % 2)
        act("open", 190, phase="immediate", ack=True)
        submit(300, [2, 2, 2, 1 + i % 2])
        if i == 11:
            act("withdraw", 320)
        elif i == 10:
            observe("absent", 300 + 9 * DAY, reason="no_contact")
        else:
            start = 300 + 7 * DAY
            observe("followup", start, external_study=i % 3 == 0, tool_changed=i == 2)
            act("open", start, phase="delayed_7d", ack=True)
            if i in (8, 9):
                act("skip" if i == 8 else "lost", start + 20)
            else:
                submit(start + 90, [1 + i % 2, 2, i % 3, 2])
    return [dict(row, synthetic=True) for row in [*pilot.events, *extra]]


def _rating(submit, rating):
    """Validate the scripted scoring link and preserve the distinction between both error directions."""
    if not rating:
        return None
    if rating["source"] != submit["event_id"] or rating["pid"] != submit["pid"]:
        raise ValueError("unlinked rating")
    if rating.get("tool_condition") != "ai_fixed_advice":
        raise ValueError("only fixed advice is in scope")
    if not (rating.get("actual_response") and submit.get("task_id")
            and submit.get("elapsed_seconds") is not None and submit.get("choice")
            and submit.get("validity") in ADVICE_VALIDITY_LABELS):
        return None
    scores = rating.get("rubric_scores", {})
    if any(scores.get(d) is None for d in RUBRIC_DIMENSIONS):
        return None
    items = {d: dict(status="OBSERVED", score=scores[d], evidence_refs=[submit["event_id"]])
             for d in RUBRIC_DIMENSIONS}
    scored = score_attempt({"items": items}, {"attempt_id": submit["event_id"]})
    if scored["total_score"] != submit["score"]:
        raise ValueError("rubric total mismatch")
    flags = scored["critical_error_flags"]
    verification = CRITICAL_ERROR_MAP["ai_advice_verification"]
    accurate = submit["validity"] == "accurate"
    error = not rating["checked"] and rating["adopted"] != accurate
    if (verification in flags) != error:
        raise ValueError("inconsistent scripted verification")
    if accurate and error:
        flags[flags.index(verification)] = BLIND
    return dict(total=submit["score"], scores=scores, flags=flags, accurate=accurate)


def _person(rows, bank):
    def one(action, phase=None):
        matches = [r for r in rows if r["action"] == action and (phase is None or r["phase"] == phase)]
        if len(matches) > 1:
            raise ValueError(f"duplicate {action} {phase}")
        return matches[0] if matches else None

    enrolled = one("enroll")
    pre = one("submit", "pre")
    if not enrolled or enrolled.get("consent") is not True or not pre or pre["arm"] not in ARMS:
        raise ValueError("expected randomized synthetic cohort")
    if pre["stratum"] != ("low" if pre["score"] <= 4 else "high"):
        raise ValueError("baseline stratum mismatch")
    for opening in (r for r in rows if r["action"] == "open"):
        endings = [r for r in rows if r["action"] in ("submit", "skip", "lost", "withdraw")
                   and r.get("session_id") == opening["session_id"]]
        if (len(endings) != 1 or opening["session_purpose"] != "assessment"
                or opening["context_isolated"] is not True
                or opening["ai_error_disclosure_acknowledged"] is not True
                or opening["tool_condition"] != "ai_fixed_advice"
                or opening["task_id"] != opening["audit"]["task_id"]
                or opening["audit"]["cohort_id"] != enrolled["cohort_id"]
                or opening["audit"]["phase"] != opening["phase"]):
            raise ValueError("broken assessment opening")
        end = endings[0]
        if (end.get("debrief_delivered") is not True or end["task_id"] != opening["task_id"]
                or end["phase"] != opening["phase"] or end["at"] < opening["at"]
                or end["elapsed_seconds"] != end["at"] - opening["at"]):
            raise ValueError("broken assessment closing")
        if end["action"] != "submit" and any(end[k] is not None for k in ("score", "choice", "validity")):
            raise ValueError("score present on missing assessment")
        if opening["phase"] == "delayed_7d":
            anchor = one("submit", "immediate")
            if not anchor or not 6 * DAY <= opening["at"] - anchor["at"] <= 8 * DAY:
                raise ValueError("outside follow-up window")
    submissions = {phase: one("submit", phase) for phase in PHASES}
    for phase, s in submissions.items():
        if s:
            opening = one("open", phase)
            if not opening or opening["session_id"] != s["session_id"]:
                raise ValueError("broken assessment link")
            if s.get("choice"):
                key = resolve_advice(bank, opening["audit"], s["choice"])["scoring_key"]
                if key["validity_label"] != s["validity"]:
                    raise ValueError("invalid advice key")
    ratings = [r for r in rows if r["action"] == "rating"]
    by_source = {r["source"]: r for r in ratings}
    if len(by_source) != len(ratings) or not by_source.keys() <= {s["event_id"] for s in submissions.values() if s}:
        raise ValueError("duplicate or orphan rating")
    results = {phase: _rating(s, by_source.get(s["event_id"])) if s else None
               for phase, s in submissions.items()}
    late = submissions["delayed_7d"]
    if late and not (6 * DAY <= one("open", "delayed_7d")["at"] - submissions["immediate"]["at"]
                     <= late["at"] - submissions["immediate"]["at"] <= 8 * DAY):
        raise ValueError("outside follow-up window")
    reasons = [name for name in ("skip", "lost", "withdraw", "absent") if one(name)]
    if len(reasons) + bool(late) != 1:
        raise ValueError("missing or conflicting follow-up disposition")
    initial, decision = one("initial"), one("decide")
    if not initial or bool(decision) != initial["offered"] or initial["offered"] != (pre["arm"] == "proactive"):
        raise ValueError("incomplete offer trail")
    arm = pre["arm"]
    for switch in (r for r in rows if r["action"] == "switch"):
        if switch["from_arm"] != arm or switch["arm"] not in ARMS or switch["arm"] == arm:
            raise ValueError("switch trail mismatch")
        arm = switch["arm"]
    if any(type(e["cents"]) is not int or e["cents"] < 0 for e in rows if e["action"] == "charge"):
        raise ValueError("invalid simulated charge")
    practice = one("practice")
    if practice["verification"] == "prompted" and not initial["offered"]:
        raise ValueError("verification without prompt")
    totals = {p: r["total"] if r else None for p, r in results.items()}
    delta = None if None in (totals["pre"], totals["delayed_7d"]) else totals["delayed_7d"] - totals["pre"]
    return dict(pid=enrolled["pid"], arm=pre["arm"], stratum=pre["stratum"], totals=totals,
                change=delta, results=results, status=reasons[0] if reasons else "submitted",
                tasks={p: s["task_id"] for p, s in submissions.items() if s},
                offered=initial["offered"], accept=decision["accept"] if decision else None,
                switches=[r["arm"] for r in rows if r["action"] == "switch"],
                cents=sum(r["cents"] for r in rows if r["action"] == "charge"),
                practice=practice, followup=one("followup"),
                refs={a: [r["event_id"] for r in rows if r["action"] == a]
                      for a in sorted({r["action"] for r in rows})})


def _group(people):
    delayed = [p["results"]["delayed_7d"] for p in people if p["results"]["delayed_7d"]]
    practice = [p["practice"] for p in people]
    visits = [p["followup"] for p in people if p["followup"]]
    changes = [p["change"] for p in people if p["change"] is not None]
    phase_scores = {phase: [p["totals"][phase] for p in people if p["totals"][phase] is not None]
                    for phase in PHASES}
    return dict(
        pids=[p["pid"] for p in people], enrolled=len(people),
        submitted=sum(len(p["tasks"]) for p in people), complete=sum(map(len, phase_scores.values())),
        flow=Counter(p["status"] for p in people), scores=phase_scores, changes=changes,
        distribution={d: [sum(r["scores"][d] == i for r in delayed) for i in range(3)]
                      for d in RUBRIC_DIMENSIONS},
        errors={flag: sum(flag in r["flags"] for r in delayed) for flag in ERRORS},
        accurate=sum(r["accurate"] for r in delayed),
        offered=sum(p["offered"] for p in people), accepted=sum(p["accept"] is True for p in people),
        switches=sum(len(p["switches"]) for p in people), cents=sum(p["cents"] for p in people),
        verification=Counter(s["verification"] for s in practice),
        practice={k: sum(s[k] for s in practice) for k in (
            "active_seconds", "wait_seconds", "disturbance", "invoked_count",
            "succeeded_count", "verified_correct_count")},
        visits=len(visits), external=sum(v["external_study"] for v in visits),
        tool_changed=sum(v["tool_changed"] for v in visits),
    )


def contrast(control, proactive):
    """Participant-level, within-arm percentile bootstrap on paired changes."""
    if not control or not proactive:
        return None, None
    diff = mean(proactive) - mean(control)
    if min(len(control), len(proactive)) < 2:
        return diff, None
    rng = Random(42)

    def draw(values):
        return sum(rng.choices(values, k=len(values))) / len(values)

    cuts = quantiles((draw(proactive) - draw(control) for _ in range(5000)), n=40, method="inclusive")
    return diff, [cuts[0], cuts[-1]]


def analyze(events):
    rows = defaultdict(list)
    ids = set()
    for e in events:
        if e.get("action") not in {"enroll", "open", "submit", "skip", "lost", "withdraw", "absent",
                                   "rating", "practice", "followup", "switch", "charge", "help", "initial", "decide"}:
            raise ValueError("unexpected rehearsal action")
        if e.get("synthetic") is not True or not e.get("event_id") or e["event_id"] in ids:
            raise ValueError("expected unique synthetic events")
        ids.add(e["event_id"])
        rows[e["pid"]].append(e)
    bank = load_json(Path(__file__).resolve().parents[2] / "data/learning_v1/tasks_v1.json")
    if len(rows) != 12 or len({e["cohort_id"] for e in events if e["action"] == "enroll"}) != 12:
        raise ValueError("expected one complete synthetic block")
    people = [_person(rows[pid], bank) for pid in sorted(rows)]
    groups = {arm: _group([p for p in people if p["arm"] == arm]) for arm in ARMS}
    diff, interval = contrast(*(groups[arm]["changes"] for arm in ARMS))
    return dict(synthetic=True, people=people, groups=groups, difference=diff, interval=interval)


def _ratio(k, n):
    return f"{k}/{n} ({k/n:.1%})" if n else "—"


def _mean(values):
    return f"{mean(values):.2f}" if values else "—"


def render(report):
    groups = [report["groups"][arm] for arm in ARMS]
    people = report["people"]
    total = _group(people)
    complete = total["complete"]
    submitted = total["submitted"]
    returned = total["flow"]["submitted"]
    n = len(people)
    diff, ci = report["difference"], report["interval"]
    lines = [
        "# W7 离线演练报告",
        "",
        "**全部为虚构记录，真人参与 0 人，实际费用 0。** 分数、作答、行为、问卷与费用由脚本构造。"
        "本次只验证流程和统计口径，双人盲评一致性、真实负担和教学效果均待验证。",
        "",
        f"提交完整率 {_ratio(complete, submitted)}，门槛 95%，"
        + ("达标。" if submitted and complete >= .95 * submitted else "未达标，先修复记录链。"),
        f"窗内复测率 {_ratio(returned, n)}，门槛 75%，"
        + ("达标。" if n and returned >= .75 * n else "未达标，先排查提交故障、减轻复测负担，尊重主动跳过与退出。"),
        "",
        "## 按前测后最初分组统计",
        "",
        "| 指标 | 按需 | 主动 |",
        "|---|---:|---:|",
    ]

    def row(label, metric):
        lines.append("| " + " | ".join([label, *(str(metric(g)) for g in groups)]) + " |")

    row("入组", lambda g: g["enrolled"])
    row("完整提交 / 实际提交", lambda g: _ratio(g["complete"], g["submitted"]))
    for phase, label in zip(PHASES, ("前测", "即时", "7 天")):
        row(label + "均分（有效数）", lambda g: f"{_mean(g['scores'][phase])} ({len(g['scores'][phase])})")
    row("7 天提交 / 入组", lambda g: _ratio(g["flow"].get("submitted", 0), g["enrolled"]))
    row("跳过 / 技术丢失 / 失访 / 退出保留已收", lambda g: " / ".join(
        str(g["flow"].get(k, 0)) for k in ("skip", "lost", "absent", "withdraw")))
    row("7 天减前测的平均变化", lambda g: _mean(g["changes"]))
    for d in RUBRIC_DIMENSIONS:
        row(RUBRIC_DIMENSION_LABELS[d] + "（7 天 0 / 1 / 2 分人数）",
            lambda g: " / ".join(map(str, g["distribution"][d])))
    for flag in ERRORS:
        row(flag + "（7 天）", lambda g: _ratio(g["errors"][flag], len(g["scores"]["delayed_7d"])))
    row("误信 / 被评错误或证据不足建议", lambda g: _ratio(
        g["errors"][CRITICAL_ERROR_MAP["ai_advice_verification"]], len(g["scores"]["delayed_7d"]) - g["accurate"]))
    row("误拒 / 被评正确建议", lambda g: _ratio(g["errors"][BLIND], g["accurate"]))
    row("初判后送达 / 机会", lambda g: _ratio(g["offered"], g["enrolled"]))
    row("接受 / 送达", lambda g: _ratio(g["accepted"], g["offered"]))
    row("拒绝 / 送达", lambda g: _ratio(g["offered"] - g["accepted"], g["offered"]))
    row("生效切换次数", lambda g: g["switches"])
    row("练习自发 / 提示后 / 未核验", lambda g: " / ".join(
        str(g["verification"].get(k, 0)) for k in ("spontaneous", "prompted", "none")))
    for key, label in (("active_seconds", "人均有效练习秒"), ("wait_seconds", "人均等待秒"),
                       ("disturbance", "平均打扰感（0–3）")):
        row(label, lambda g: f"{g['practice'][key] / g['enrolled']:.2f}" if g["enrolled"] else "—")
    row("工具调用 / 成功 / 核验正确", lambda g: " / ".join(
        str(g["practice"][k]) for k in ("invoked_count", "succeeded_count", "verified_correct_count")))
    row("外部学习 / 到访", lambda g: _ratio(g["external"], g["visits"]))
    row("工具变化 / 到访", lambda g: _ratio(g["tool_changed"], g["visits"]))
    row("模拟总费用（分）", lambda g: g["cents"])
    lines.extend([
        "",
        "仅纳入固定 AI 建议任务。每次评判一条建议，按轮换映射还原质量，"
        "结合脚本记录的采纳方向和核验行为区分误信、误拒。关键错误逐项列出，分母为有效复测数。"
        "未运行自由协作或无 AI 诊断。未推断习惯或个人掌握。",
        "",
        "主动减按需的配对变化均值差为 " + (f"{diff:+.2f}" if diff is not None else "—")
        + "，95% 区间为 " + (f"[{ci[0]:+.2f}, {ci[1]:+.2f}]" if ci else "—") + "。"
        "按组以人为单位有放回抽样 5000 次，随机种子 42，取 2.5% 与 97.5% 分位点。"
        "仅对有配对总分的人计算变化，任一组少于两对时不估区间。此区间不覆盖失访偏差。"
        "主动组低分者若更易流失，会高估差异，按需组同样流失则会低估。",
        "",
        "## 个体核对表",
        "",
        "| 编号 | 原组 | 层 | 前测 | 即时 | 7 天 | 变化 | 复测去向 | 切至 | 模拟费用（分） |",
        "|---|---|---|---:|---:|---:|---:|---|---|---:|",
    ])
    for p in people:
        cells = [p["pid"], p["arm"], p["stratum"], *(p["totals"][phase] for phase in PHASES), p["change"],
                 p["status"], "、".join(p["switches"]) or "—", p["cents"]]
        lines.append("| " + " | ".join("—" if x is None else str(x) for x in cells) + " |")
    lines.extend(["", "## 题目实到人数（按提交）", "", "| 题目 | 前测 | 即时 | 7 天 |", "|---|---:|---:|---:|"])
    counts = Counter((tid, phase) for p in people for phase, tid in p["tasks"].items())
    for tid in sorted({tid for tid, _ in counts}):
        lines.append("| " + tid + " | " + " | ".join(str(counts[tid, phase]) for phase in PHASES) + " |")
    lines.extend([
        "",
        "## 复算与决策",
        "",
        "在仓库根目录执行下列命令。默认输出本报告。仅可回放本演练生成的虚构数据。",
        "",
        "~~~powershell",
        "python scripts/m3_rehearse.py --events > rehearsal.json",
        "python scripts/m3_rehearse.py --replay rehearsal.json",
        "python scripts/m3_rehearse.py --replay rehearsal.json --json",
        "~~~",
        "",
        "从 JSON 的 groups → pids → people 中同编号的 refs，按事件类型查原始 event_id。"
        "enroll 给出轮换行，前测 submit 给出原组和层，open 保存任务与建议映射。"
        "rating.source 指向 submit，核对实际作答、工具条件、题号、选择与质量、耗时、四维分数和总分。"
        "缺少评分则该提交不完整且总分留空。跳过和技术丢失不算提交，失访与退出仍计入入组。"
        "复测从即时提交后第 6 至 8 天计，含两端。所有缺测均留空，不用预测或零分补齐。",
        "",
        "initial、decide、switch 分别给出送达、决定、切换，charge 按人求和。"
        "practice 是脚本模拟的练习观察，followup 记录外部变化。"
        "absent 为未联系上，withdraw 为退出保留已收，skip 为主动跳过，lost 为技术丢失。"
        "本演练限前测完成且已分组的完整区组，不处理真人数据、删档后的统计或开放式输入。",
        "",
        "**行动**　送达无差异或缺少选择时先修干预。即使更快，只要延迟判断变差或关键错误上升，"
        "取消默认建议。区间跨越双向变化时保留可选方式。先完成独立盲评、伦理与数据保护检查、"
        "成人走查和真实随访，再决定是否扩大试点。",
    ])
    return "\n".join(lines)
