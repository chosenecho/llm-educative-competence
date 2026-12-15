"""Invariants for the position experiment and the attribution boundaries."""
import unittest
from copy import deepcopy

from conditions import CASES, jobs, opaque, OUT, ARMS
from results import solve, replicated
from audit import check_request, load, unpack
import position


class Conditions(unittest.TestCase):
    def test_cross(self):
        trials = dict(jobs())
        self.assertEqual(len(trials), 40)
        self.assertEqual(len(set(map(opaque,trials))), 40)
        for key, c in CASES.items():
            for arm in ARMS:
                k = f"{key}-1-{arm}"
                self.assertEqual(trials[k], trials[f"{key}-2-{arm}"])
                system, user = trials[k]["messages"]
                base = trials[key + "-1-A"]["messages"]
                self.assertTrue(user["content"].startswith(c["ask"]))
                self.assertEqual(system == base[0], arm != "B")
                self.assertEqual(user == base[1], arm in "AB")
                for candidate in ("C","D","E"):
                    self.assertEqual(c[candidate] in user["content"], candidate == arm)

    def test_position(self):
        trials = dict(position.jobs())
        for name, req in trials.items():
            key, cycle, arm = name.split("-")
            sys, first, assistant, last = req["messages"]
            c = CASES[key]["C"]
            self.assertEqual(c in first["content"], arm=="before")
            self.assertEqual(c in last["content"], arm=="now")
            self.assertEqual(assistant, {"role":"assistant","content":"收到"})
            self.assertTrue(CASES[key]["ask"] in last["content"])

    def test_puzzle(self):
        self.assertEqual(solve("甲乙丙","甲乙 甲丙","")["last"],["丙","乙"])
        self.assertEqual(solve("甲乙丙","甲乙 乙丙","")["last"],["丙"])
        self.assertEqual(solve("甲乙丙","甲乙 乙甲","")["last"],[])
        self.assertEqual(solve("甲乙丙","甲乙","丙")["last"],["乙"])

    def test_no_automatic_support(self):
        rows = deepcopy(load(OUT / "report.json")["direct_and_web"])
        self.assertNotIn("GRID",replicated(rows,"C")["with_web"])
        rows["BEAT-web-C"]["feasible"] = None
        self.assertNotIn("BEAT",replicated(rows,"C")["with_web"])
        rows["BEAT-2-C"]["feasible"] = False
        self.assertNotIn("BEAT",replicated(rows,"C")["direct"])

    def test_wire(self):
        row = load(OUT / "web/BEATC-off-2.json")
        old = list(map(unpack,row["request"]["messages"]))
        check_request(row, old, "ok")
        for change in [
            lambda r:r["request"]["messages"].pop(1),
            lambda r:r["forwarded"]["messages"][0].update(content="changed"),
            lambda r:r["forwarded"].update(metadata={}),
            lambda r:r.update(tool_count=1),
        ]:
            copy = deepcopy(row)
            change(copy)
            with self.assertRaises(ValueError):
                check_request(copy, old, "mutated")


if __name__ == "__main__":
    unittest.main()
