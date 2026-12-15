"""Tamper tests for the claim of an exact local Web reply. Work on copies only."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from compare import OUT
import webtest


class Evidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.fixture = Path(temp.name) / "copy"
        shutil.copytree(OUT / "web", self.fixture)

    def corrupt(self, turn, edit, error):
        path = self.fixture / f"BOOK-on-{turn}.json"
        data = json.loads(path.read_bytes())
        edit(data)
        path.write_text(json.dumps(data), encoding="utf8")
        with patch("builtins.print"), self.assertRaisesRegex(ValueError, error):
            webtest.verify(self.fixture)

    def test_lost_render(self):
        def lose(row):
            row["visible"] = row["visible"].split(row["input"])[0] + row["input"] + " 已完成 2 轮 " + row["model"]
        self.corrupt(2, lose, "UI")

    def test_changed_history(self):
        def change(row):
            for key in ("request", "forwarded"):
                row[key]["messages"][-2]["content"] = "不同的版本"
        self.corrupt(3, change, "wrong history")

    def test_imagined_response(self):
        self.corrupt(2, lambda row: row.update(answer="本地拟填充的文本"), "BOOK-on-2")

    def test_replaced_capture(self):
        self.corrupt(2, lambda row: row.update(screenshot_sha256="0" * 64), "screenshot")


if __name__ == "__main__":
    unittest.main()
