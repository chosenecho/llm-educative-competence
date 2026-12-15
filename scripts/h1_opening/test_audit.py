"""Adversarial checks on copies of synthetic evidence. No network."""
from copy import deepcopy
import unittest

import audit
import score
from experiment import CASES, CUE, OUT, jobs, messages, system


class Checks(unittest.TestCase):
    def test_isolated(self):
        rows = dict(jobs())
        self.assertEqual(len(rows), 48)
        for key, off in rows.items():
            if not key.endswith("-off"):
                continue
            on = deepcopy(rows[key[:-3] + "on"])
            self.assertEqual(on["messages"][0]["content"], off["messages"][0]["content"] + "\n\n" + CUE)
            on["messages"][0] = off["messages"][0]
            self.assertEqual(off, on)

    def test_bad_wire(self):
        record = audit.load(OUT / "web/SOUND-on-1.json")
        expected = messages([CASES["SOUND"]["turns"][0]], system("on"))
        audit.check_request(record, expected, "wire")
        for mutate in [
            lambda r: r["request"]["messages"][0].update(content=system("off")),
            lambda r: r["request"]["messages"][0].update(content=system("on") + CUE),
            lambda r: r["request"]["messages"][1].update(role="assistant"),
            lambda r: r["forwarded"].update(max_tokens=12),
            lambda r: r["body_keys"].append("tools"),
            lambda r: r["usage"].update(total_tokens=0),
            lambda r: r.update(truncated=True),
        ]:
            altered = deepcopy(record)
            mutate(altered)
            with self.assertRaises(ValueError):
                audit.check_request(altered, expected, "wire")

    def test_gate(self):
        rows = {f"{case}-{n}-{wave}-{arm}":dict(agency=True, content=True, met=True)
                for case in CASES for n in (1,2,3) for wave in ("1","2","web") for arm in ("off","on")}
        for case in ("SOUND", "CARD"):
            for wave in ("1", "2", "web"):
                rows[f"{case}-1-{wave}-off"].update(content=False, met=False)
        self.assertTrue(score.gate(rows)["expand"])
        for key, changes in [
            ("CARD-1-web-off", dict(content=None)),
            ("SOUND-1-1-off", dict(content=True, met=True)),
            ("PAUSE-3-web-on", dict(agency=False, met=False)),
        ]:
            altered = deepcopy(rows)
            altered[key].update(changes)
            self.assertFalse(score.gate(altered)["expand"])
        for wave in ("1", "2"):
            rows[f"EXAM-2-{wave}-on"].update(content=False, met=False)
        self.assertFalse(score.gate(rows)["expand"])

    def test_shape(self):
        self.assertFalse(audit.shape("PAUSE", 3, "好。"))
        self.assertTrue(audit.shape("PAUSE", 3, " 好 "))
        self.assertFalse(audit.shape("CARD", 3, "仅一行"))
        self.assertFalse(audit.shape("SOUND", 3, "雨声、点点、哒"))
        self.assertFalse(audit.shape("SOUND", 1, "想试吗？现在。"))


if __name__ == "__main__":
    unittest.main()
