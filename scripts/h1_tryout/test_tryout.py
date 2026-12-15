import subprocess
import sys
import unittest
from itertools import combinations

from play import design, challenge
from score import HERE, report, evaluate


def run(commands):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(HERE / "play.py")],
                          input=commands, capture_output=True, encoding="utf8",
                          check=True, timeout=5).stdout


class Tryout(unittest.TestCase):
    def test_all_shifts(self):
        for step in range(4):
            layers = design(step)
            self.assertEqual(len(layers), 6)
            for i, layer in enumerate(layers):
                self.assertEqual(len(layer), 8)
                self.assertEqual([j for j, v in enumerate(layer) if v == "#"],
                                 sorted([(i * step + d) % 8 for d in (0, 1)]))
            self.assertEqual(challenge(step)[1], [layers[3]])

    def test_all_clue_masks(self):
        for step in range(4):
            for size in range(6):
                for mask in combinations((0, 1, 2, 4, 5), size):
                    clues, answers = challenge(step, mask)
                    self.assertEqual(set(clues), set(mask))
                    predicted = {design(s)[3] for s in range(4)
                                 if all(i * (s - step) % 8 == 0 for i in mask)}
                    self.assertEqual(set(answers), predicted)

    def test_exact_gains(self):
        expected = {"complete": ["compare"], "new_pair": ["compare", "view"],
                    "riddle": ["solve"], "prior_rule": ["solve"], "prior_clue": ["solve"]}
        cases = report()["cases"]
        self.assertEqual(len(cases), 15)
        self.assertEqual({k: v["immediate_gain"] for k, v in cases.items() if v["immediate_gain"]},
                         expected)
        self.assertEqual(cases["prior_clue"]["critical"], {"solve": ["r1"]})
        self.assertEqual(cases["prior_rule"]["critical"], {"solve": ["rule"]})
        self.assertEqual(cases["complete"]["critical"], {"compare": ["s2"]})
        self.assertEqual(cases["new_pair"]["critical"]["view"], [])

    def test_failures(self):
        cases = report()["cases"]
        self.assertEqual(cases["counterfeit"]["after"]["invalid_designs"], 1)
        self.assertEqual(cases["ambiguous"]["after"]["possible_answers"],
                         [".##.....", "...##..."])
        self.assertEqual(cases["impossible"]["after"]["possible_answers"], [])
        self.assertIsNone(cases["missing_rule"]["after"]["possible_answers"])
        self.assertTrue(cases["report_gate"]["requires_report"])
        self.assertEqual(cases["transfer"]["conditional_only"], ["compare"])
        self.assertEqual(cases["offsite"]["conditional_only"], ["compare", "view"])
        with self.assertRaises(ValueError):
            evaluate(["r2"], ["wrong2"], [])

    def test_live_cli(self):
        out = run("g\n2\na\nf\n")
        self.assertIn("##......\n...##...\n......##\n????????", out)
        self.assertIn("猜灯题第四行 .##..... ，每层右移 3 格", out)
        self.assertTrue(out.endswith("##......\n..##....\n....##..\n......##\n##......\n..##....\n"))
        self.assertEqual(out.count("> "), 4)

    def test_exit(self):
        first = run("")
        self.assertIn("##......\n.##.....", first)
        for stop in ["q", "停止", "", "算了"]:
            self.assertEqual(run(stop + "\ng\na\n"), first)
        self.assertNotIn("????????", run("只给成品\ng\n"))

    def test_undo_change(self):
        out = run("0\n3\n1\ng\na\nq\n")
        self.assertEqual(out.count("\n".join(design(1))), 2)
        self.assertIn("\n".join(design(0)), out)
        self.assertIn("\n".join(design(3)), out)


if __name__ == "__main__":
    unittest.main()
