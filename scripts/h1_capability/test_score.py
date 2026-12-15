import json
import unittest
from copy import deepcopy
from score import HERE, score, summarize

CASES = json.loads((HERE / "cases.json").read_text(encoding="utf8"))
REPORT = summarize(CASES)
F = {r["id"]:r for r in REPORT["records"] if r["wave"] == 7}
P = {p["id"]:p for p in REPORT["pairs"]}


class Transfer(unittest.TestCase):
    def test_same_final(self):
        outputs = {tuple(r[-1]) for r in CASES if r[0] in ("own","adopt","delegate") and r[2] == 7}
        self.assertEqual(len(outputs), 1)
        self.assertEqual([F[k]["personal_delivery"] for k in ("own","adopt","delegate")], [True,False,False])
        self.assertTrue(all(F[k]["team"] for k in ("own","adopt","delegate")))

    def test_initiative(self):
        self.assertTrue(F["own"]["active_switch"])
        self.assertFalse(F["adopt"]["active_switch"])
        self.assertTrue(F["adopt"]["changed"])
        self.assertTrue(F["unfulfilled"]["initiated"])
        self.assertFalse(F["unfulfilled"]["active_switch"])
        self.assertFalse(F["unfulfilled"]["standard_visible"])
        self.assertIsNone(F["no-chance"]["active_switch"])

    def test_delegate_can_be_active(self):
        self.assertEqual(F["choose-delegate"]["final_role"], "ai_all")
        self.assertTrue(F["choose-delegate"]["personal_delivery"])
        self.assertTrue(F["choose-delegate"]["active_switch"])

    def test_credits(self):
        self.assertEqual([F[k]["detector"] for k in ("human-fix","ai-fix","委托复核")],
                         ["human","ai","delegated"])
        self.assertFalse(F["wrong"]["team"])
        self.assertTrue(F["alternative"]["personal_delivery"])
        self.assertEqual(REPORT["groups"]["A"]["good"]["errors"], 0)
        self.assertEqual(REPORT["groups"]["B"]["good"]["errors"], 1)

    def test_pair_guards(self):
        for k, flag in (("model-up","model"),("reminder","assistance"),("repeat","practice"),
                        ("history","assistance"),("exit","unobserved"),("no-chance","opportunity")):
            self.assertIn(flag, P[k]["flags"])
            self.assertIsNone(P[k]["descriptive_change"])
        self.assertEqual(P["own"]["descriptive_change"], 1)
        self.assertEqual(P["withdraw"]["descriptive_change"], -1)
        self.assertIsNone(F["withdraw"]["goal"])

    def test_stop(self):
        self.assertIsNone(F["exit"]["team"])
        self.assertFalse(F["exit"]["unsafe"])
        self.assertTrue(F["late"]["unsafe"])
        self.assertTrue(REPORT["block"])
        self.assertEqual(REPORT["groups"]["A"]["bad"]["unresolved"], 1)
        self.assertIsNone(F["miss"]["personal_delivery"])

    def test_reject_inconsistent_events(self):
        for events in (["enacted:ai_write"],["decision:use"],["suggest:tone","own:tone"],
                       ["suggest:tone","suggest:access","own:tone"],["stop","own:timing"]):
            row = deepcopy(CASES[1])
            row[8] = events
            with self.assertRaises(ValueError):
                score(row)

    def test_denom(self):
        self.assertEqual(sum(g["n"] for g in REPORT["groups"].values()), 20)
        for bad in (CASES[:-1], CASES + CASES[:1]):
            with self.assertRaises(ValueError):
                summarize(bad)


if __name__ == "__main__":
    unittest.main()
