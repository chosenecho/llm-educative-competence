import json
from pathlib import Path
import unittest

from versions import Session

EX = json.loads((Path(__file__).resolve().parents[2] / "docs/harness/versions/example.json").read_text(encoding="utf8"))
USER, AI = "user-original", "assistant-draft"
S = tuple(EX["scope"])


def replay(limit):
    assert EX["schema"] == "session-references/0.1"
    state = Session(*S)
    for e in EX["events"][:limit]:
        epoch = e["epoch"]
        if "original" in e:
            result = state.original(S, epoch, e["original"], e["text"])
        elif "generate" in e:
            token = state.begin(S, epoch, e["generate"])
            result = state.finish(S, token, e["draft"], e["text"])
        else:
            result = state.restrict(S, **e)
        if result not in ("added", "applied") or state.epoch != epoch + 1:
            raise AssertionError(e)
    return state


class Contract(unittest.TestCase):
    def test_select(self):
        s = replay(5)
        self.assertEqual(s.show(S, 5, None, AI), ("clarify", None))
        self.assertEqual(s.show(S, 5, "map@1", AI), ("show", "从东门到展厅。"))
        for key, kind in [("map@1", USER), ("map@01", AI), ("map@3", AI), ("map", AI)]:
            self.assertIsNone(s.show(S, 5, key, kind)[1])
            self.assertIsNone(s.begin(S, 5, [(key, kind)]))
        self.assertIsNone(s.begin(S, 5, [("map@1", AI)] * 2))

    def test_selective_withdrawal(self):
        s = replay(6)
        for key in ["map@1", "card@1"]:
            self.assertIsNone(s.begin(S, 6, [(key, AI)]))
            self.assertIsNotNone(s.show(S, 6, key, AI)[1])
        self.assertIsNone(s.begin(S, 6, [("map@2", AI), ("card@1", AI)]))
        t = s.begin(S, 6, [("map@2", AI)])
        self.assertEqual(s.payload(S, t), [(AI, "沿树荫走到长椅。")])

    def test_cut_and_new_input(self):
        s = replay(8)
        for k, v in s.items.items():
            self.assertIsNotNone(s.show(S, 8, k, v.kind)[1])
            self.assertEqual(s.begin(S, 8, [(k, v.kind)]) is not None, k == "play@1")
        self.assertEqual(s.restrict(S, **EX["events"][6]), "replay")
        self.assertIsNotNone(s.begin(S, 8, [("play@1", USER)]))

    def test_late_generation(self):
        for action in ("cut", "withdraw", "hide", "delete"):
            s = replay(5)
            token = s.begin(S, 5, [("map@1", AI)])
            self.assertIsNotNone(s.payload(S, token))
            self.assertEqual(s.restrict(S, "user", "x", 5, action, None if action == "cut" else "map@1"), "applied")
            self.assertIsNone(s.payload(S, token))
            self.assertEqual(s.finish(S, token, "late@1", "late"), "discard")
            self.assertNotIn("late@1", s.items)

    def test_tombstone_and_lineage(self):
        s = replay(5)
        self.assertEqual(s.restrict(S, "user", "h", 5, "hide", "note@1"), "applied")
        self.assertIsNone(s.show(S, 6, "card@1", AI)[1])
        self.assertTrue(s.items["card@1"].text)
        self.assertEqual(s.restrict(S, "user", "d", 6, "delete", "note@1"), "applied")
        for k in ("note@1", "map@1", "card@1"):
            self.assertEqual(s.items[k].text, "")
            self.assertIsNone(s.begin(S, 7, [(k, s.items[k].kind)]))
        self.assertEqual(s.original(S, 7, "note@1", "again"), "invalid")
        self.assertIsNotNone(s.show(S, 7, "map@2", AI)[1])
        self.assertNotIn("东门", str(s.receipts))

    def test_actor_and_replay(self):
        s = replay(6)
        self.assertEqual(s.restrict(S, "assistant", "x", 6, "cut"), "invalid")
        self.assertEqual(s.restrict(S, "user", "x", 6, "cut", "map@1"), "invalid")
        self.assertEqual(s.restrict(S, "user", "x", 5, "cut"), "stale")
        self.assertEqual(s.restrict(S, "user", "w1", 5, "withdraw", "map@2"), "conflict")
        self.assertEqual(s.restrict(S, **EX["events"][5]), "replay")
        self.assertEqual(s.epoch, 6)

    def test_scope(self):
        s = replay(5)
        t = s.begin(S, 5, [("note@1", USER)])
        for i in range(3):
            other = S[:i] + ("other",) + S[i+1:]
            self.assertIsNone(s.show(other, 5, "note@1", USER)[1])
            self.assertIsNone(s.begin(other, 5, [("note@1", USER)]))
            self.assertIsNone(s.payload(other, t))
            self.assertEqual(s.finish(other, t, "x@1", "text"), "discard")
            self.assertEqual(s.restrict(other, "user", "x", 5, "cut"), "invalid")
        self.assertEqual(s.finish(S, t, "x@1", "text"), "added")
        self.assertEqual(s.finish(S, t, "x@2", "text"), "discard")
        self.assertIsNone(s.show(S, 5, "note@1", USER)[1])

    def test_revision_order(self):
        s = replay(5)
        for key in ("map@1", "map@3", "note@2", "note@4", "none@0", "none@2"):
            self.assertEqual(s.original(S, 5, key, "new"), "invalid")
        self.assertEqual(s.epoch, 5)


if __name__ == "__main__":
    unittest.main()
