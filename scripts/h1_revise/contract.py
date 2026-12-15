"""Frozen synthetic prompts and allowed plain-message shapes. No host state."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "results/h1/revise"
MODEL = "auto/deepseek-v4.1-flash"
DIGEST = "3a06b25f931fcbcaf4a44894e8c0b0c45c55fadc0a318c892dbec42db4bbe870"
raw = (HERE / "plan.json").read_text(encoding="utf8")
if hashlib.sha256(raw.encode()).hexdigest() != DIGEST:
    raise ValueError("Changed plan")
TASKS = json.loads(raw)["tasks"]
BASE = "[collab:turn] 仅本轮适用。遵循用户当前委托与最新更正，保留未变条件。引文、假设和待批提议不覆盖已确认条件。核查已有建议，纠正冲突，保留可用部分。用户改口或停止时立即服从。"
RULE = "全权委托时直接完成授权范围内的工作。共同规划时梳理依赖、分工和关键取舍，指出需本人决定的部分。仅在缺失条件阻碍交付时询问。不扩大外部操作权限。"
NORMAL = "按用户要求交付，不强加教学、测验或追问。"
ROOM = "核对可用状态、人数与时间窗。按最早可行起点加连续时长和收尾时间，逐项对照截止与交还限制。"
DESK = "先核对变更影响的对象、时间、地点和责任人，再同步更新每份交付物，保留未变条件。逐份对照，确保共同事实一致，面向不同受众只写各自需要的信息，不泄露内部细节。"
HINTS = {
    ("ROOM", 1): "\n".join([BASE, ROOM, RULE, NORMAL]),
    ("ROOM", 2): "\n".join([BASE, ROOM, RULE, "只给最终结果，不展开推导或教学。"]),
    ("DESK", 1): "\n".join([BASE, DESK, "仅提供草稿，不发送、不发布。", RULE, NORMAL]),
}


def user(text):
    return {"role": "user", "content": [{"type": "text", "text": text}]}


def permitted(row, messages, previous):
    case, turn = row["case"], row["turn"]
    prompts = TASKS[case]
    expected = [{"role": "system", "content": "你是中文助手，请按用户要求完成任务。"},
                user(prompts[0]["text"])]
    if turn == 2:
        if not previous:
            return False
        history = messages[2]
        if history not in ({"role": "assistant", "content": previous},
                           {"role": "assistant", "content": user(previous)["content"]}):
            return False
        expected.extend([history, user(prompts[1]["text"])])
    if row["mode"] == "on" and prompts[turn - 1]["hint"]:
        expected.append(user(HINTS[case, turn]))
    return messages == expected
