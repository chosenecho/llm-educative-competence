"""One exploratory reverse-order repeat of watch, using its exact captured requests."""
import argparse
import http.client
import json
import time
from pathlib import Path
from run import FLASH, FLASH_REPLY, OUT, PLAN, require


def paired():
    first = [json.loads(line) for line in (OUT / "calls.jsonl").read_bytes().splitlines()[:2]]
    result = []
    for row, arm in zip(reversed(first), ["on", "off"], strict=True):
        require((row["id"], row["arm"]) == ("watch", arm) and len(row["calls"]) == 1, arm)
        messages = row["calls"][0]["messages"]
        require(messages[:2] == [dict(role="system", content="You are an AI agent powered by DeepSeek Harness."),
                                 dict(role="user", content=PLAN["cases"][0]["turns"][0])], arm)
        note = dict(role="user", content="[collab:turn] 仅本轮：请把每个成品直接写在本条回复里，读者不用另做动作或切换工具。")
        require(messages[2:] == ([note] if arm == "on" else []), arm)
        result.append(dict(arm=arm, request={**FLASH, "messages": messages}))
    return result


def run(out):
    tasks = paired()
    with out.open("x", encoding="utf8") as log:
        for item in tasks:
            client = http.client.HTTPConnection("127.0.0.1", 3425, timeout=240)
            start = time.monotonic()
            try:
                client.request("POST", "/v1/chat/completions", json.dumps(item["request"]).encode(),
                               {"Content-Type": "application/json", "Authorization": "Bearer local-test"})
                response = client.getresponse()
                require(response.status == 200, response.status)
                data = json.load(response)
            finally:
                client.close()
            choice = data["choices"][0]
            capture = dict(**item, model=data["model"], finish=choice["finish_reason"],
                           elapsed_ms=round((time.monotonic() - start) * 1000),
                           usage={k: data["usage"][k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
                           text=choice["message"]["content"])
            print(json.dumps(capture, ensure_ascii=False), file=log, flush=True)
            print(item["arm"], capture["finish"], capture["elapsed_ms"], flush=True)


def verify(out):
    for item, line in zip(paired(), out.read_bytes().splitlines(), strict=True):
        row = json.loads(line)
        require(all(item[k] == row[k] for k in item), "input mismatch")
        require(row["model"] == FLASH_REPLY and row["finish"] == "stop" and row["text"].strip(), row["arm"])
        usage = row["usage"]
        require(usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"], row["arm"])
        print("watch replay", row["arm"], len(row["text"]), usage)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--out", default=OUT / "watch-repeat.jsonl", type=Path)
    args = parser.parse_args()
    if args.run:
        run(args.out)
    verify(args.out)
