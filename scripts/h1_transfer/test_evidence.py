"""Negative controls for the offline checks. Never write to the recorded evidence."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from display import unlist
from shadow import OUT, results
from trial import config, HERE, verify


class Integrity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def test_truncated_classifier(self):
        shutil.copyfile(OUT / "classification.json", self.base / "classification.json")
        lines = (OUT / "predictions.jsonl").read_bytes().splitlines()
        (self.base / "predictions.jsonl").write_bytes(b"\n".join(lines[:-1]))
        with self.assertRaises(ValueError):
            results(self.base)

    def test_stale_hint(self):
        where = OUT / "paired"
        shutil.copyfile(where / "cases.json", self.base / "cases.json")
        rules = json.loads(subprocess.check_output(["node", str(HERE / "score.mjs")]))
        rows = [json.loads(s) for s in (where / "calls.jsonl").read_bytes().splitlines()]
        first, second = next(r["calls"] for r in rows if r["id"] == "04-08" and r["arm"] == "on")
        second["messages"].append(first["messages"][-1])
        (self.base / "calls.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "04-08"):
            verify(self.base, config(rules, False), rules["instruction"])

    def test_list_text(self):
        self.assertEqual(unlist("1. 3.5 和 2\n2. 4"), "3.5 和 2\n4")

    def test_missing_web_answer(self):
        folder = self.base / "web"
        shutil.copytree(OUT / "web", folder)
        path = folder / "LIGHT-off-2.json"
        row = json.loads(path.read_bytes())
        row["visible"] = row["visible"].split(row["input"])[0] + row["input"] + " 已完成 2 轮 2 步 " + row["model"]
        path.write_text(json.dumps(row), encoding="utf8")
        check = subprocess.run([sys.executable, "-B", HERE / "web.py", "--out", folder], capture_output=True)
        self.assertNotEqual(check.returncode, 0)
        self.assertIn(b"missing display", check.stderr)


if __name__ == "__main__":
    unittest.main()
