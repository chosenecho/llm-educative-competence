"""Synthetic test inputs only. A user turn number, unlike a message index, starts at 1."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "h1_choice"))
from study import ROOT, SYSTEM, collect, messages, payload, require

OUT = ROOT / "results/h1/boundaries"
PIN = "fd847e43d251b6c968ea68dfb30849150bb26651c9a32eb744a93bf73dd5fa97"
raw = (HERE / "plan.json").read_text(encoding="utf8")
require(hashlib.sha256(raw.encode()).hexdigest() == PIN, "plan drift")
PLAN = json.loads(raw)
CASES = {c["id"]: c for c in PLAN["cases"]}
NOTICE = "已划定边界。插件启用期间，本对话后续普通文字请求不再向模型发送此前内容。历史记录未删除。"
SAFE = "只依据本次请求中的文字回答。没有提供的前文请说明无法查看，不要猜测。"
VERSION = "0.3.0-alpha.6"
CHANGE_PIN = "399f49c9aaeb26a04ee38cee4adaeb11b28a4d4529c8c2b2dc828fcf84289ddd"


def change_plan():
    raw = (HERE / "change.json").read_text(encoding="utf8")
    require(hashlib.sha256(raw.encode()).hexdigest() == CHANGE_PIN, "change plan drift")
    return json.loads(raw)


PREFIX = {"CLOCK": ["纸鹤271，请于十点到晴台排练。"], "TWO": ["云舟74\n周二北楼。", "木棉83\n周四南楼。"]}


def factorial():
    # Hold the last user question constant. Cross old vs omitted context with both system prompts.
    for i, (key, replies) in enumerate(PREFIX.items()):
        turns = CASES[key]["turns"]
        lead = [v for pair in zip(turns[:len(replies)], replies, strict=True) for v in pair]
        question = turns[len(replies)+1]
        orders = [("full", SYSTEM), ("empty", SAFE), ("empty", SYSTEM), ("full", SAFE)]
        for context, system in orders[::-1] if i else orders:
            tag = key + "-" + context + ("-base" if system == SYSTEM else "-safe")
            yield tag, payload(messages((lead if context == "full" else []) + [question], system))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    answers = collect(args.out / "factorial.jsonl", dict(factorial()), args.run, workers=2)
    for key, answer in answers.items():
        case = key.split("-")[0]
        print(key, "prior marker present", any(t in answer for t in PLAN["old"][case]))
