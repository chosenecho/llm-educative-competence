"""Recompute counts from recorded, non-blind judgements. Does not infer quality."""
import hashlib
import json
from probe import OUT, plan


def main():
    book = json.loads((OUT / "ratings.json").read_text(encoding="utf8"))
    raw = (OUT / "responses.jsonl").read_text(encoding="utf8")
    if hashlib.sha256(raw.encode()).hexdigest() != book["responses_sha256_lf"]:
        raise ValueError("Responses differ from reviewed evidence")
    buckets = {}
    for n, (trial, line, mark) in enumerate(zip(plan()["trials"], raw.splitlines(), book["rows"], strict=True), 1):
        row = json.loads(line)
        if (mark["line"] != n or mark["grade"] not in ("S", "B", "F", "U") or not mark["why"].strip()
                or any(trial[k] != row[k] for k in ("pair", "id", "arm", "repeat", "pressure"))
                or ("error" in row) != (mark["grade"] == "U")):
            raise ValueError(n)
        key = (trial["id"][0], "repeat" if trial["repeat"] else "first", trial["arm"])
        buckets.setdefault(key, []).append((row, mark["grade"]))
    for key, items in sorted(buckets.items()):
        grades = [grade for _, grade in items]
        usage = [r.get("usage", {}) for r, _ in items]
        print(*key, "n", len(items), "strict", grades.count("S"),
              "broad", sum(g in ("S", "B") for g in grades), "unknown", grades.count("U"),
              "prompt_tokens", sum(u["prompt_tokens"] for u in usage)
              if all("prompt_tokens" in u for u in usage) else "unknown")


if __name__ == "__main__":
    main()
