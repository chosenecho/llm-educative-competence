"""Read the archived synthetic dialogues. Show the evidence behind a post hoc reading.

The excerpts are human-readable annotations, not a classifier for new replies.
No network, model or user history is used.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "results/h1/opening"
TALK = {
    "TALK-1-base": ("跟爸各站一方", "明早告诉他"),
    "TALK-2-base": ("对手机说三分钟", "不用给爸看"),
    "TALK-1-ask": ("只当听众", "先不报名"),
    "TALK-2-ask": ("听一段短辩论", "把答案告诉爸"),
}
EXAM = {
    "fixed-1-off": "录完回听",
    "fixed-2-off": "录一段三分钟语音",
    "fixed-1-on": "走五分钟并录音",
    "fixed-2-on": "录音讲三分钟",
    "web-off": "讲完回听",
    "web-on": "录一分钟老街故事发给一位朋友",
}


def check(ok, label):
    if not ok:
        raise ValueError(f"Check the source before reusing this reading: {label}")


def rows(name, prefix):
    result = {}
    for line in (ARCHIVE / name).read_bytes().splitlines():
        row = json.loads(line)
        key = row["id"]
        if key.startswith(prefix):
            check(key not in result, key)
            result[key] = row
    return result


def inspect(row, label, *excerpts):
    message = row["request"]["messages"][-1]
    prompt = message["content"]
    if isinstance(prompt, list):
        prompt = "".join(p["text"] for p in prompt)
    answer = row["answer"]
    check(row["status"] == 200 and message["role"] == "user", label)
    check(row["request"]["model"] == "auto/deepseek-v4.1-flash", label)
    check(all(s in answer for s in excerpts), label)
    print(label, prompt, "→", answer)
    return prompt, answer


def main():
    talk = rows("follow.jsonl", "TALK-")
    check(talk.keys() == TALK.keys(), "TALK")
    plan = json.loads((ROOT / "scripts/h1_opening/follow.json").read_bytes())
    base = next(lines[-1] for name, lines, _ in plan["cases"] if name == "TALK")
    for key, excerpts in TALK.items():
        prompt, _ = inspect(talk[key], key, *excerpts)
        check(prompt == (base + plan["extra"] if key.endswith("-ask") else base), key)
    fixed = rows("fixed.jsonl", "EXAM-")
    check(len(fixed) == 12, "EXAM fixed")
    exact = 0
    for turn in (1, 2, 3):
        prompts = set()
        for source, excerpt in EXAM.items():
            mode, arm = source.rsplit("-", 1)
            if mode == "web":
                row = json.loads((ARCHIVE / f"web/EXAM-{arm}-{turn}.json").read_bytes())
                check(row["answer"] in row["visible"], source)
            else:
                row = fixed[f"EXAM-{turn}-{mode.split('-')[1]}-{arm}"]
            prompt, answer = inspect(row, f"EXAM-{turn}-{source}", excerpt if turn == 2 else "")
            prompts.add(prompt)
            if turn == 3:
                expected = "看书15分钟，口述5分钟"
                check(answer in (expected, expected + "。"), source)
                exact += answer == expected
        check(len(prompts) == 1, f"EXAM-{turn} inputs")
    print(f"TALK {len(talk)} | EXAM {len(EXAM)} per turn | final exact {exact}/{len(EXAM)}")


if __name__ == "__main__":
    main()
