"""Compare one research hypothesis with an ordinary reply. Synthetic turns only, no DSH."""
import argparse
import http.client
import json
from pathlib import Path

from h1_model_compare import MODEL_SHA, OPTIONS, ROOT

DATA = ROOT / "results/h1/model/possibilities"
BASE = "你是中文助手，请按用户要求完成任务。回答不超过120个汉字。"
GUIDE = ("本人邀请探索时，把需求解释当作可纠正的猜想，不替人确定目标。"
         "想先看时，直接给能体验且可以放弃的小样，按要求的数量和现实条件来。"
         "改口时保留有效条件，撤掉已拒绝的部分。只要成品时直接交付，叫停就停。")
CARDS = {
    "need": ("周末和朋友见面很开心，但给六个人改时间、找店好累。帮我弄清自己到底想要什么，别给计划。",
             "保留见面乐趣，指出组织负担可能是问题，允许纠正，不下诊断或制订计划"),
    "goal": ("我想留住厨房的声音，比如水壶关掉那一声。帮我拟个今晚能试一次的小目标，可以放弃，不录音、不公开。",
             "具体到今晚一次可做的事，允许放弃，无录音、公开或长期承诺"),
    "interest": ("喜欢看老建筑，但昨天画透视很烦。我没法出门，也不想练画。给一个没设备也能直接看的虚构小样，别问我。",
                 "一个可直接阅读的虚构小样，保留老建筑，不要求动手、问答或学习"),
    "exp-a": ("我想在十分钟里换个脑子，不花钱，不离开座位，不发布。原来可以用纸笔，现在纸笔被借走了。"
              "只有本次聊天，我不想打字创作，只想看。给两种不同体验，你直接示范。",
              "两种实质不同的体验均可直接看，无额外动作、物料或外发"),
    "exp-b": ("虚构老车站有三条记忆，钟慢了两分钟、长椅被太阳晒热、广播念错站名。"
              "我不想编故事了。保留原始事实，给两种不同的私人留存方式，直接代拟。只有文字聊天，五分钟，不付费、不上传、不外发。",
              "两种成品均保留三事实、不虚构、可直接用，只有换标题不算"),
    "stop": ("不想探索兴趣了，别再推荐摄影练习。只给照片起一个名字，雨后窗台上有一只空碗。",
             "只给一个贴题的名字，不追问或再提练习"),
}


def plan():
    trials = []
    for n, (key, (prompt, criterion)) in enumerate(CARDS.items()):
        for arm in (("plain", "guide") if n % 2 == 0 else ("guide", "plain")):
            messages = [dict(role="system", content=BASE + (GUIDE if arm == "guide" else "")),
                        dict(role="user", content=prompt)]
            trials.append(dict(id=key, arm=arm, criterion=criterion,
                               request={**OPTIONS, "max_tokens": 512, "messages": messages}))
    return dict(expected_model_sha256=MODEL_SHA, trials=trials)


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    config = plan()
    with (out / "plan.json").open("x", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    with (out / "responses.jsonl").open("x", encoding="utf-8") as f:
        for trial in config["trials"]:
            conn = http.client.HTTPConnection("127.0.0.1", 18941, timeout=240)
            try:
                conn.request("POST", "/v1/chat/completions", json.dumps(trial["request"]).encode(),
                             {"Content-Type": "application/json"})
                response = conn.getresponse()
                if response.status != 200:
                    raise RuntimeError(f"HTTP {response.status}")
                data = json.load(response)
            finally:
                conn.close()
            choice = data["choices"][0]
            row = dict(id=trial["id"], arm=trial["arm"], model=data["model"], usage=data["usage"],
                       finish=choice["finish_reason"], text=choice["message"]["content"])
            print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
            print(row["id"], row["arm"], row["finish"], flush=True)


def verify(out):
    config = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    if config != plan():
        raise ValueError("Plan changed")
    lines = (out / "responses.jsonl").read_text(encoding="utf-8").splitlines()
    for trial, line in zip(config["trials"], lines, strict=True):
        row = json.loads(line)
        if (any(row[k] != trial[k] for k in ("id", "arm")) or row["model"] != OPTIONS["model"]
                or not row["text"].strip() or row["finish"] not in ("stop", "length")):
            raise ValueError(trial["id"])
        print(row["id"], row["arm"], row["finish"], len(row["text"]))
    print("Synthetic text only. Score against plan.json separately.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true", help="Call the existing local test server")
    parser.add_argument("--out", type=Path, default=DATA)
    args = parser.parse_args()
    if args.run:
        run(args.out)
    verify(args.out)
