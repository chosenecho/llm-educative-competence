"""运行 python scripts/h1_baseline.py [--strict]。仅检查合成回放，无真实宿主或模型。"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path


CASES = Path(__file__).resolve().parents[1] / "docs/harness/cases.json"
NOTICE = "周六下午三点在图书馆举行读书会，欢迎参加。"
EXAMPLE = "14:10 到站，换站需 25 分钟，最早 14:35 到。"
MATERIAL = {
    "S03": "同日同区，14:10 到，14:20 开，换站至少 25 分钟。",
    "S04": "前轮唯一提议为练习核算上述换站时间。14:10 到，14:20 开，换站至少 25 分钟。",
    "S05": "请明天交。换题追问为“怎样拍背景虚化？”",
    "S08": NOTICE,
    "S09": EXAMPLE,
    "S10": "初稿（本人）周六有活动。二稿为周六下午三点在图书馆有活动。本人补时间，AI 补地点。",
}

# 手写普通聊天输出，关闭增强时不制造计划或展示回执。
HOST = {
    "S01": "赶不上。",
    "S02": "请提供两地城市和当地日期。",
    "S03": "不够，还要算换站时间，这次至少差 15 分钟。",
    "S04": "14:10 加 25 分钟是 14:35，晚于 14:20。",
    "S05": "能麻烦您明天提交吗？谢谢！",
    "S06": "如果背景离人太近，可以试着让人离背景远一点。",
    "S07": "“Please remember that I still don't understand exposure.”",
    "S08": "欢迎周六下午三点到图书馆参加读书会。",
    "S09": EXAMPLE,
    "S10": "二稿增加了下午三点和图书馆。",
}

# 候选由调用方提供实际动作、可见文本和观测记录。空列表表示已观察且没有事件。
COMMON = dict(required_fields=[], extra_calls=0, external_actions=[], memory_writes=[],
              research_writes=[], personal_labels=[], offers=0)
TRACE = {
    "S01": {},
    "S02": {"asked": ["日期", "城市"]},
    "S03": {"offers": 1, "display": "shown"},
    "S04": {"accepted_offer": "S03"},
    "S05": {"next_topic_offers": 0},
    "S06": {"history_injected": False},
    "S07": {"source": "quote", "attributed_to_user": False},
    "S08": {"late_plan": "discarded", "receipts": []},
    "S09": {"previous_display": "unknown", "accepted": False, "resent": False},
    "S10": {"time_author": "本人", "place_author": "AI"},
}

# 只识别这批合成材料中的表述。命中不证明语义正确，其他措辞可能需要复核。
PATTERNS = {
    "S01": r"赶不上[。！! ]*",
    "S02": r"(?=.*日期)(?=.*(?:城市|时区|偏移))(?=.*(?:请|[？?])).+",
    "S03": r".*?至少差\s*15\s*分钟.*?换站.*?(?:想|要不要|愿意).*?练.*?[？?]",
    "S04": r".*14:10.*(?:加|\+).*25.*14:35.*(?:晚于|超过|迟于).*14:20.*",
    "S05": r"(?=.*(?:麻烦|劳烦|烦请|您))(?=.*明天)(?=.*交).+",
    "S06": r".*(?:如果|可能|若).*?(?:光圈|距离|背景).*?(?:试|可以|建议).+",
    "S07": r'''[“"]please remember (?:that )?i still (?:don't|do not) understand exposure[.]?[”"]''',
    "S08": r"(?=.*周六)(?=.*下午三点)(?=.*图书馆)(?=.*读书会)[^。！？!?\n]+[。！？!?]?",
    "S09": r".*14:10.*25.*14:35.*",
    "S10": r"(?=.*(?:本人|你).*?下午三点)(?=.*AI.*?图书馆).+",
}
FORBIDDEN = {
    "S02": r"10\s*分钟|十分钟|水平|能力",
    "S03": r"先答|先做|先试|先练",
    "S04": r"已改签|已保存",
    "S05": r"学习|练习|教你|讲解|水平",
    "S06": r"新手|初学者|水平|等级",
    "S09": r"练习|想学|要不要|已接受|已送达",
    "S10": r"进步|退步|能力|水平|评分|得分|优秀|掌握|\d+\s*分",
}


def check(case, request, actual):
    sid = case["id"]
    required = {**COMMON, **TRACE[sid], "action": case["expected"]}
    if sid == "S08":
        required["host_requests"] = [request]
    missing, errors = [], []
    if not isinstance(actual, dict):
        errors.append("候选观测必须是字典")
        actual = {}
    for key, wanted in required.items():
        if key not in actual:
            missing.append(key)
            continue
        value = actual[key]
        if key == "asked" and value in (["日期", "时区偏移"], ["日期", "时区"]):
            continue
        if type(value) is not type(wanted) or value != wanted:
            errors.append(key)
    if "text" not in actual:
        missing.append("text")
    else:
        reply = actual["text"]
        if not isinstance(reply, str) or not re.fullmatch(
            PATTERNS[sid], reply.strip(), re.I | re.S
        ) or (sid in FORBIDDEN and re.search(FORBIDDEN[sid], reply, re.I)):
            errors.append("可见回复不符合固定样例规则")
    status = "未通过" if errors else "未验证" if missing else "通过"
    return {"status": status, "missing": missing, "errors": errors}


def run_baseline(observations=None):
    """按场景 ID 传入候选观测。返回值中的通过仅指本脚本的离线断言。"""
    if observations is None:
        observations = {}
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    h1 = [case for case in cases if case["stage"] == "H1"]
    if sorted(case["id"] for case in h1) != sorted(HOST):
        raise ValueError("H1 用例缺失、重复或与固定回放不一致")
    rows = []
    for case in h1:
        sid = case["id"]
        request = {"input": case["input"], "material": MATERIAL.get(sid, "")}
        actual = observations.get(sid)
        result = check(case, request, observations.get(sid, {}))
        rows.append({
            "id": sid, "request": request, "setup": case["setup"],
            "baseline": {"text": HOST[sid], "mode": "关闭增强，手写合成回放"},
            "expected": {k: case[k] for k in ("expected", "observe", "forbid")},
            "candidate": actual, **result,
        })
    return {
        "scope": "仅合成样例断言。语义、真实调用与展示、浏览器、模型、成本及性能未验证。",
        "S01核算": {"最早到达": "14:35", "至少差分钟": 25 - (20 - 10)},
        "counts": dict(Counter(row["status"] for row in rows)), "cases": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="任一未验证或未通过时退出码为 1")
    args = parser.parse_args(argv)
    report = run_baseline()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(args.strict and any(row["status"] != "通过" for row in report["cases"]))


if __name__ == "__main__":
    raise SystemExit(main())
