from dataclasses import replace
import unittest

from reference import Item, Ref, Selection, View, resolve


class VersionContract(unittest.TestCase):
    def setUp(self):
        self.first = Item(Ref("A", "s", "m", 1), "assistant-draft", "visible", "周二到南楼。  \n")
        self.new = replace(self.first, ref=replace(self.first.ref, revision=2), text="周三到北楼。")
        self.view = View("A", "s", 3, (self.first, self.new))
        self.pick = Selection(self.first.ref, 3, "assistant-draft")

    def test_preserve_whitespace_and_distinct_versions(self):
        for item in (self.first, self.new):
            pick = replace(self.pick, ref=item.ref)
            self.assertEqual(resolve(self.view, pick), ("show", item.text))

    def test_source_or_role_ambiguous(self):
        self.assertEqual(resolve(self.view, None), ("clarify", None))
        for item in [replace(self.first, kind="user-original"), replace(self.first, parts=2)]:
            self.assertEqual(resolve(replace(self.view, items=(item,)), self.pick), ("clarify", None))

    def test_no_reconstruction(self):
        for rows in [(), (self.new,), (self.first, self.first), (replace(self.first, text=None),),
                     (replace(self.first, kind="comment"),)]:
            self.assertEqual(resolve(replace(self.view, items=rows), self.pick), ("unavailable", None))

    def test_changing_view(self):
        for view in [replace(self.view, epoch=4), replace(self.view, subject="B"),
                     replace(self.view, session="other"), replace(self.view, subject="")]:
            self.assertEqual(resolve(view, self.pick), ("unavailable", None))

    def test_status_at_display(self):
        for state in ("hidden", "withdrawn", "deleted", "unknown"):
            view = replace(self.view, items=(replace(self.first, state=state), self.new))
            self.assertEqual(resolve(view, self.pick), ("unavailable", None))


if __name__ == "__main__":
    unittest.main()
