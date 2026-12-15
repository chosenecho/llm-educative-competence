"""Cross-check the three Flash runs offline. Never score a person's abilities here."""
import json
from collections import defaultdict

from h1_model_compare import FLASH, FLASH_REPLY, ROOT, verify
from h1_flash_possibilities import verify as verify_exploration

DATA = ROOT / "results/h1/flash"
PREVIOUS = ROOT / "results/h1/model/extended"


def require(condition, label):
    if not condition:
        raise ValueError(label)


def load_calls(folder):
    rows = (folder / "calls.jsonl").read_text(encoding="utf8").splitlines()
    return {(r["id"], r["arm"]): r["calls"] for r in map(json.loads, rows)}


def prompt(call):
    # The preceding model answer may differ. The user turns and plugin text must not.
    return [m for m in call["messages"] if m["role"] != "assistant"]


def compare(data=DATA):
    verify(PREVIOUS)
    verify(data / "loop", flash=True)
    base = load_calls(PREVIOUS)
    flash = load_calls(data / "loop")
    totals = defaultdict(lambda: [0, 0, 0])

    def count(group, arm, usage):
        n = totals[group, arm]
        a, b = usage["prompt_tokens"], usage["completion_tokens"]
        require(type(a) is int and type(b) is int and min(a, b) > 0 and usage["total_tokens"] == a + b,
                f"Token accounting: {group} {arm}")
        n[0] += 1
        n[1] += a
        n[2] += b

    for key, calls in flash.items():
        for i, (old, new) in enumerate(zip(base[key], calls, strict=True)):
            require(prompt(old) == prompt(new), f"Changed instructions: {key} turn {i + 1}")
            require(new["finish"] == "stop", f"Incomplete answer: {key} turn {i + 1}")
            count("loop", key[1], new["usage"])
            if i == 0:
                count("loop-first", key[1], new["usage"])

    for title, case in [("ACT-01", "act"), ("KIT-02", "kit"), ("QUOTE", "quote")]:
        for arm in ("off", "on"):
            path = data / "web" / f"{title}-{arm}.json"
            item = json.loads(path.read_text(encoding="utf8"))
            wire = item["forwarded"]
            require(wire["model"] == FLASH["model"] and item["returned_models"] == [FLASH_REPLY], path)
            require(item["finish_reason"] == "stop" and item["calls"] == 1, path)
            # Web has its own system message and uses typed text blocks.
            expected = [{"role": m["role"], "content": [{"type": "text", "text": m["content"]}]}
                        for m in flash[case, arm][0]["messages"][1:]]
            require(wire["messages"][1:] == expected, f"Web and AgentLoop differ: {path}")
            count("web", arm, item["usage"])

    for row in verify_exploration(data / "explore"):
        require(row["model"] == FLASH_REPLY, row["id"])
        count("explore", row["arm"], row["usage"])
    print("group arm calls input output total")
    for key, (n, a, b) in sorted(totals.items()):
        print(*key, n, a, b, a + b)
    print("The first-turn subtotal is part of loop. Review visible answers separately.")


if __name__ == "__main__":
    compare()
