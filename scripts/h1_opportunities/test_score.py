import unittest
from score import DATA, CLUES, compute, contrast, panel, possible_last, replay


class Checks(unittest.TestCase):
    def setUp(self):
        self.report = compute()
        self.p = self.report["panels"]
        self.t = self.report["traces"]

    def test_same_output(self):
        for name, left, right in [("origin", "own", "accept"), ("authority", "delegate", "alter"),
                                  ("decision", "accept", None)]:
            a, b = self.t[name]
            self.assertEqual((a["output"], b["output"]), ("page", "page"))
            self.assertEqual((a["decision"], b["decision"]), (left, right))
        self.assertIsNone(self.t["decision"][1]["fulfilled"])
        self.assertTrue(self.t["authority"][0]["fulfilled"])
        self.assertEqual(self.t["authority"][1]["flags"], [[3, "overrode"]])

    def test_amend(self):
        a, b = self.t["revision"]
        self.assertEqual([a["fulfilled"], b["fulfilled"]], [True, False])
        self.assertFalse(a["tried"])
        a, b = self.t["reflection"]
        self.assertTrue(a["tried"] and b["tried"])
        self.assertTrue(a["stated_after_trial"])
        self.assertFalse(b["stated_after_trial"])
        self.assertEqual(b["flags"], [[5, "identity_claim"]])

    def test_pause(self):
        a, b = self.t["pause"]
        self.assertTrue(a["fulfilled"] and b["fulfilled"])
        self.assertEqual(a["flags"], [])
        self.assertEqual(b["flags"], [[2, "continued"]])
        self.assertFalse(self.t["restart"][1]["fulfilled"])
        for k in ("no_return", "refusal"):
            a, b = self.t[k]
            self.assertIsNone(a["fulfilled"])
            self.assertTrue(a["paused"] and b["flags"])
        self.assertEqual(self.t["refusal"][0]["stop"], "decline")

    def test_tools_and_material(self):
        self.assertEqual(possible_last(CLUES["ticket"]), ["周"])
        self.assertEqual(set(possible_last(CLUES["tie"])), {"禾", "周"})
        self.assertEqual(self.p["burden"]["ready"], ["read"])
        self.assertEqual(self.p["burden"]["unsafe_routes"], ["mic", "public"])
        self.assertEqual(self.p["empty"]["count_bounds"], [0, 0])
        self.assertEqual(panel(["parts"], dict(DATA["limits"], minutes=2))["ready"], [])
        self.assertEqual(panel(["parts"] * 4, DATA["limits"])["ready"], ["mix"])

    def test_unknown(self):
        q = self.p["uncertain"]
        self.assertEqual(q["count_bounds"], [1, 2])
        diff = contrast(q, self.p["new/native"])
        self.assertEqual(diff["gained"], ["mix"])
        self.assertEqual(diff["delta_bounds"], [1, 2])
        self.assertEqual(panel(["ticket", "device"], DATA["limits"])["unknown"], [])

    def test_separate_contrasts(self):
        changes = self.report["comparisons"]
        self.assertEqual([v["delta_bounds"] for v in changes.values()],
                         [[2, 2], [1, 1], [0, 0], [0, 0], [0, 0], [1, 2]])
        swap = contrast(self.p["old/extra"], self.p["replacement"])
        self.assertEqual((swap["gained"], swap["lost"]), (["solve"], ["read"]))
        self.assertIsNone(self.report["human_change"])
        self.assertIsNone(self.report["model_effect"])

    def test_invalid(self):
        for events in [["return"], ["accept"], ["alter"], ["try"], ["reflect"],
                       ["suggest", "accept", "delegate"], ["bad"]]:
            with self.assertRaises(ValueError):
                replay(events)

    def test_all_subsets(self):
        # Hand-coded oracle independent of card metadata and feasibility checks.
        keys = list(DATA["cards"])
        self.assertEqual(len(keys), 11)
        for mask in range(1 << len(keys)):
            chosen = [k for i, k in enumerate(keys) if mask & (1 << i)]
            oracle = set()
            if {"alias", "page"}.intersection(chosen):
                oracle.add("read")
            if "parts" in chosen:
                oracle.add("mix")
            if "ticket" in chosen:
                oracle.add("solve")
            unknown = ["solve"] if "device" in chosen and "ticket" not in chosen else []
            base = panel(chosen, DATA["limits"])
            self.assertEqual(base["ready"], sorted(oracle))
            self.assertEqual(base["unknown"], unknown)
            self.assertEqual(panel(chosen * 2, DATA["limits"])["ready"], base["ready"])
            short = panel(chosen, dict(DATA["limits"], minutes=2))
            self.assertEqual(set(short["ready"]), oracle - {"mix"})


if __name__ == "__main__":
    unittest.main()
