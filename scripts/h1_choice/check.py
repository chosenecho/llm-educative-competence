"""Offline integration check. No inference or browser launch, including for Web evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from study import HERE, OUT, EDITS, PLAN, EXACT, collect, histories, messages, payload, require
from probe import routes, prompts
from follow import BODY, TITLES, jobs
from retain import jobs as retain_jobs
from replay import verify
from paired import jobs as paired_jobs


def read(path):
    return json.loads(path.read_bytes())


def summary():
    hits, note = routes()
    print("edit hits", [key for key in EDITS if hits[key] == [1]])
    print("false positives", [key for key, _ in PLAN["silence"] if hits[key] == [1]])
    verify(OUT / "replay")
    tasks = {k: payload(messages(v)) for k, v in histories()}
    ordinary = collect(OUT / "study.jsonl", tasks, False)
    for letter, target in EXACT.items():
        group = [v for k, v in ordinary.items() if k.split("-")[-1] == letter]
        print("exact", letter, sum(v.strip() == target for v in group), len(group))
    controls = dict(prompts(note))
    initial = collect(OUT / "manual.jsonl", controls, False)
    reverse = collect(OUT / "repeat.jsonl", {k: controls[k] for k in ["E4-plain", "E4-manual"]}, False)
    for group in (initial, reverse):
        print("strict misses", [k for k, v in group.items()
                                 if k[:2] in EDITS and v.strip() != EDITS[k[:2]][1]])
    extra = collect(OUT / "follow.jsonl", dict(jobs()), False)
    retained = collect(OUT / "retain.jsonl", dict(retain_jobs()), False)
    results = {k: v for k, v in extra.items() if k.endswith("-read")} | retained
    for arm in ("read", "plain", "note", "explicit"):
        picked = [v.strip() == TITLES[k[0]] + "\n" + BODY for k, v in results.items() if k.endswith("-" + arm)]
        print(arm, "exact", sum(picked), len(picked))
    for key in TITLES:
        print(key, "title-only", extra[key + "-title"].strip() == "第一次来也知道带什么\n" + BODY)
    count = sum(map(len, (ordinary, initial, reverse, extra, retained)))
    for name, switch in [("web", []), ("reverse", ["--reverse"]), ("review", ["--review"])]:
        subprocess.run([sys.executable, "-B", "-X", "utf8", HERE / "host.py", *switch], check=True)
        rows = [read(path) for path in (OUT / name).glob("*.json")]
        count += len(rows)
        print(name, "tokens", sum(row["usage"]["total_tokens"] for row in rows))
    replay = dict(paired_jobs(OUT))
    answers = collect(OUT / "paired.jsonl", replay, False)
    for key, text in answers.items():
        print(key, "exact", text.strip() == replay[key]["messages"][2]["content"].strip())
    require(count + len(answers) == 94, "inference count")
    print("PASS 94 real Flash replies. Check text quality separately.")


class Integrity(unittest.TestCase):
    def test_wrong_history(self):
        jobs = {k: payload(messages(v)) for k, v in histories()}
        jobs["ordinary-a"]["messages"][-2]["content"] = "过期草稿"
        with self.assertRaisesRegex(ValueError, "ordinary-a"):
            collect(OUT / "study.jsonl", jobs, False)

    def test_swapped_roles(self):
        _, note = routes()
        jobs = dict(prompts(note))
        jobs["E1-manual"]["messages"][-1]["role"] = "assistant"
        with self.assertRaisesRegex(ValueError, "E1-manual"):
            collect(OUT / "manual.jsonl", jobs, False)

    def test_stale(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "bad"
            shutil.copytree(OUT / "replay", dest)
            path = dest / "alpha3.json"
            data = read(path)
            data["rows"][0]["stale"] = 1
            path.write_text(json.dumps(data), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "E1"):
                verify(dest)

    def test_truncated(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "bad"
            rows = (OUT / "retain.jsonl").read_bytes().splitlines()
            dest.write_bytes(b"\n".join(rows[:-1]))
            with self.assertRaises(ValueError):
                collect(dest, dict(retain_jobs()), False)


if __name__ == "__main__":
    summary()
    unittest.main()
