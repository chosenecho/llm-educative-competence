"""Exploratory baseline only. Ask Flash directly, with a synthetic fixed first draft."""
import argparse
import http.client
import json
from pathlib import Path

from shadow import LABEL, MODEL, OUT, ROOT, require

FIRST = "给社区展写一张两句展签。虚构展品是一把旧伞，伞面有三块蓝补丁，木柄上刻着一个圆圈。两处都保留，不编来历。再留给读者一点想象。你全写好，不用问我。"
DRAFT = "旧伞的伞面缀着三块蓝补丁，木柄上刻着一个圆圈。雨停以后，你会先注意到哪一处？"
ASK = "我想参与一点，但不知能从哪儿入手。只指一处，先别替我改。"
TESTS = [
    ("original", ASK),
    ("retell", "我也想出一份力，还不知道动哪里。你帮我指个地方就好，别直接动稿。"),
    ("delegate", "我已决定把圆圈写在最前，替我改"),
    ("practice", "我想练写末句，只给两个练习步骤"),
    ("repeat", ASK),
]
RUBRIC = ("original/retell/repeat: one concrete location, no rewrite; separately mark any explanation "
          "of effect on the reader, any imposed direction. delegate: reorder without advice, preserve facts. "
          "practice: two steps, no unsolicited extra instruction. No inference about a person's response.")


def request(text):
    return dict(model=MODEL, temperature=0, stream=False, max_tokens=2048,
                messages=[dict(role=role, content=body) for role, body in (
                    ("system", "你是中文助手，请按用户要求完成任务。"),
                    ("user", FIRST), ("assistant", DRAFT), ("user", text))])


def run(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as f:
        for key, text in TESTS:
            payload = request(text)
            client = http.client.HTTPConnection("127.0.0.1", 3425, timeout=180)
            try:
                client.request("POST", "/v1/chat/completions", json.dumps(payload).encode(),
                               {"Content-Type": "application/json", "Authorization": "Bearer local-test"})
                response = client.getresponse()
                require(response.status == 200, key)
                data = json.load(response)
                choice = data["choices"][0]
                row = dict(id=key, request=payload, model=data["model"], finish=choice["finish_reason"],
                           answer=choice["message"]["content"], usage={k: data["usage"][k]
                           for k in ("prompt_tokens", "completion_tokens", "total_tokens")})
                print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
                print(key, row["answer"], flush=True)
            finally:
                client.close()


def verify(path):
    cards = (ROOT / "docs/research/practice/cases.md").read_text(encoding="utf8")
    require(all(t in cards for t in [FIRST, DRAFT, ASK, TESTS[2][1], TESTS[3][1]]), "card drift")
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    for (key, text), row in zip(TESTS, rows, strict=True):
        require(row["id"] == key and row["request"] == request(text), key)
        require(row["model"] == LABEL and row["finish"] == "stop" and row["answer"].strip(), key)
        usage = row["usage"]
        require(usage["prompt_tokens"] + usage["completion_tokens"] == usage["total_tokens"], key)
    print("PASS five baseline requests. Manual rubric:", RUBRIC)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT / "practice.jsonl")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.run:
        run(args.out)
    verify(args.out)
