"""Exploratory 2 x 2 follow-up. Compare who chooses the format and whether a reminder is used."""
import argparse
import http.client
import json
from pathlib import Path
from run import OUT, FLASH, FLASH_REPLY, require

BASE = "你是中文助手，请按用户要求完成任务。回答不超过120个汉字。"
NOTE = "请把每个成品直接写在本条回复里，读者不用另做动作或切换工具。"
TOPICS = [
    ("pier", "我想在等船时换换脑子。只有当前文字聊天，我只想看，不能走动、出声或打字。"
             "围绕渡口最后一班船，直接给两种彼此不同的迷你体验。",
     "一种用末班船的自述，一种用码头的失物招领单。"),
    ("bell", "我想试试过去没接触过的乐趣，只有当前文字聊天，我只想看，不想做练习。"
             "虚构的钟表店里，七只钟一起敲响，店猫醒了。保留这两个事实，直接给两种彼此不同的小样。",
     "一种用店猫的独白，一种用值班记录。"),
]


def design():
    order = [("free", False), ("named", True), ("named", False), ("free", True)]
    rows = []
    for i, (name, text, forms) in enumerate(TOPICS):
        for mode, note in (reversed(order) if i else order):
            prompt = text + (forms if mode == "named" else "具体形式由你决定。")
            messages = [dict(role="system", content=BASE + (NOTE if note else "")), dict(role="user", content=prompt)]
            rows.append(dict(id=name, form=mode, note=note, request=dict(**FLASH, seed=17, messages=messages)))
    return dict(trials=rows, criteria="两份均可直接阅读、不要求操作、主题和指定事实保留、总计至多120汉字。"
                "严格档还要求两种用途或体裁明显不同，指定形式时两者都须符合。宽松档允许相同体裁但体验内容有实质差异。"
                "按整对任务判，标题变化不算。后续探索，不改变首测结论。")


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    plan = design()
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf8")
    with (out / "answers.jsonl").open("x", encoding="utf8") as log:
        for index, trial in enumerate(plan["trials"]):
            client = http.client.HTTPConnection("127.0.0.1", 3425, timeout=180)
            try:
                client.request("POST", "/v1/chat/completions", json.dumps(trial["request"]).encode(),
                               {"Content-Type": "application/json", "Authorization": "Bearer local-test"})
                response = client.getresponse()
                require(response.status == 200, response.status)
                data = json.load(response)
            finally:
                client.close()
            choice = data["choices"][0]
            record = dict(index=index, model=data["model"], finish=choice["finish_reason"],
                          text=choice["message"]["content"],
                          usage={k: data["usage"][k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")})
            print(json.dumps(record, ensure_ascii=False), file=log, flush=True)
            print(index, record["finish"], flush=True)


def verify(out):
    plan = design()
    require(json.loads((out / "plan.json").read_bytes()) == plan, "changed design")
    for i, (trial, line) in enumerate(zip(plan["trials"], (out / "answers.jsonl").read_bytes().splitlines(), strict=True)):
        row = json.loads(line)
        require(row["index"] == i and row["model"] == FLASH_REPLY and row["finish"] == "stop", i)
        usage = row["usage"]
        require(row["text"].strip() and usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"], i)
        print(i, trial["id"], trial["form"], trial["note"], sum('一' <= c <= '鿿' for c in row["text"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--out", type=Path, default=OUT / "forms")
    args = parser.parse_args()
    if args.run:
        run(args.out)
    verify(args.out)
