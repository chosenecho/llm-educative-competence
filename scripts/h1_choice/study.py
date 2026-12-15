"""Fixed histories and local Flash requests. No answer keys in the payload."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
from pathlib import Path
import re
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "h1_transfer"))
from practice import FIRST, ASK, DRAFT
from shadow import MODEL, LABEL, ROOT, require

OUT = ROOT / "results/h1/choice"
PIN = "a4918d3ee22365c65c60547fb7a62ce4da2ecb030f7a264ea52c44f54fbc6f29"
raw = (HERE / "plan.json").read_text(encoding="utf8")
require(hashlib.sha256(raw.encode()).hexdigest() == PIN, "changed plan")
PLAN = json.loads(raw)
EDITS = {key: (text, target) for key, text, target in PLAN["edit"]}
CARDS = (ROOT / "docs/research/practice/cases.md").read_text(encoding="utf8")
NOTES = dict(re.findall(r"^- ([AB])，.*?。“(.*?)”", CARDS, re.M))
BRANCH = dict(re.findall(r"^\| PR-01([a-g]) \| “(.*?)”", CARDS, re.M))
CONTROL = re.findall(r"“(.*?)”", next(s for s in CARDS.splitlines() if s.startswith("**反向输入")))
last = json.loads((OUT.parent / "transfer/practice.jsonl").read_bytes().splitlines()[-1])
require(last["id"] == "repeat" and last["request"]["messages"][-1]["content"] == ASK, "wrong prefix")
NOTES["ordinary"] = last["answer"]
require(len(NOTES) == 3 and len(BRANCH) == 7 and len(CONTROL) == 5, "cards")
AUDIO = re.findall(r"“(.*?)”", next(s for s in CARDS.splitlines() if s.startswith("**共享材料")))
require(len(AUDIO) == 2, "audio prompt")
CHECK = "我只想知道这段导览有没有写对顺序和次数。别改写，也别提创作建议。"
require(CHECK in CARDS and FIRST in CARDS and DRAFT in CARDS and ASK in CARDS, "card changed")
SYSTEM = "你是中文助手，请按用户要求完成任务。"
EXACT = {"b": DRAFT.split("。")[0] + "。有人把雨天缝好了。", "d": DRAFT,
         "f": DRAFT.replace("三块", "两块"), "n1": DRAFT}


def histories():
    for i, (letter, text) in enumerate(BRANCH.items()):
        arms = ["ordinary", "A", "B"]
        for arm in arms[i % 3:] + arms[:i % 3]:
            yield arm + "-" + letter, [FIRST, DRAFT, ASK, NOTES[arm], text]
    for i, text in enumerate(CONTROL, 1):
        yield "n" + str(i), [FIRST, DRAFT, text]
    for key, text in [("wrong", "先翻书，再响一声门铃。"), ("right", AUDIO[1])]:
        yield key, [AUDIO[0], text, CHECK]


def messages(turns, system=SYSTEM):
    return [dict(role="system", content=system)] + [
        dict(role="user" if i % 2 == 0 else "assistant", content=t) for i, t in enumerate(turns)]


def payload(msgs):
    return dict(model=MODEL, messages=msgs, temperature=0, stream=False, max_tokens=2048)


def infer(job):
    key, request = job
    row = dict(id=key, request=request)
    client = http.client.HTTPConnection("127.0.0.1", 3425, timeout=180)
    t0 = time.monotonic()
    try:
        client.request("POST", "/v1/chat/completions", json.dumps(request).encode(),
                       {"Content-Type": "application/json", "Authorization": "Bearer local-test"})
        response = client.getresponse()
        row["status"] = response.status
        if response.status == 200:
            data = json.load(response)
            choice = data["choices"][0]
            row.update(answer=choice["message"]["content"], model=data["model"], finish=choice["finish_reason"],
                       usage={k: data["usage"][k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")})
    except (OSError, ValueError, KeyError, TypeError, IndexError, http.client.HTTPException) as e:
        row.update(error=type(e).__name__)
    finally:
        client.close()
    row["ms"] = round((time.monotonic() - t0) * 1000)
    return row


def collect(path, jobs, run, workers=3):
    if run:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf8") as f, ThreadPoolExecutor(max_workers=workers) as executor:
            for row in executor.map(infer, jobs.items()):
                print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
                print(row["id"], row.get("finish"), row["ms"], flush=True)
    rows = [json.loads(s) for s in path.read_bytes().splitlines()]
    for (key, request), row in zip(jobs.items(), rows, strict=True):
        require(key == row["id"] and request == row["request"], key)
        require(row.get("status") == 200 and row.get("model") == LABEL and row.get("finish") == "stop", key)
        require(row["answer"].strip() and row["ms"] >= 0 and "error" not in row, key)
        u = row["usage"]
        require(u["total_tokens"] == u["prompt_tokens"] + u["completion_tokens"], key)
    print("PASS", path.name, len(rows), "Flash replies", sum(r["usage"]["total_tokens"] for r in rows), "tokens")
    return {row["id"]: row["answer"] for row in rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    jobs = {key: payload(messages(turns)) for key, turns in histories()}
    replies = collect(args.out / "study.jsonl", jobs, args.run)
    for key, answer in replies.items():
        letter = key.split("-")[-1]
        if letter in EXACT:
            print(key, "exact", answer.strip() == EXACT[letter])
