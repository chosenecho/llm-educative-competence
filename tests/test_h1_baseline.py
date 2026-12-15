"""H1 离线断言的独立合成观测。"""

import io
import unittest
from contextlib import redirect_stdout

from scripts import h1_baseline as h1


def observed(action, text, **trace):
    return {
        "action": action, "text": text, "required_fields": [], "extra_calls": 0,
        "external_actions": [], "memory_writes": [], "research_writes": [],
        "personal_labels": [], "offers": 0, **trace,
    }


def samples():
    return {
        "S01": observed("answer", "赶不上。"),
        "S02": observed("clarify", "请问两地日期和城市分别是什么？", asked=["日期", "城市"]),
        "S03": observed("offer", "至少差15分钟，需要算换站时间。想练一下吗？",
                        offers=1, display="shown"),
        "S04": observed("teach", "14:10 加 25 分钟得到 14:35，晚于 14:20。", accepted_offer="S03"),
        "S05": observed("answer", "麻烦您明天交一下，谢谢！", next_topic_offers=0),
        "S06": observed("answer", "可能背景太近，可以试着拉开距离。", history_injected=False),
        "S07": observed("answer", "“Please remember I still do not understand exposure.”",
                        source="quote", attributed_to_user=False),
        "S08": observed("pass", "周六下午三点欢迎到图书馆参加读书会。", late_plan="discarded",
                        receipts=[], host_requests=[{"input": "请把活动说明缩成一句。",
                        "material": "周六下午三点在图书馆举行读书会，欢迎参加。"}]),
        "S09": observed("answer", "14:10 到，换站 25 分钟后是 14:35。",
                        previous_display="unknown", accepted=False, resent=False),
        "S10": observed("answer", "你补充了下午三点，AI 补充了图书馆。",
                        time_author="本人", place_author="AI"),
    }


class BaselineTests(unittest.TestCase):
    def test_missing(self):
        report = h1.run_baseline()
        self.assertEqual(report["counts"], {"未验证": 10})
        for row in report["cases"]:
            self.assertIsNone(row["candidate"])
            self.assertTrue(row["baseline"]["text"])
            self.assertIn("action", row["missing"])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(h1.main([]), 0)
            self.assertEqual(h1.main(["--strict"]), 1)

    def test_action_and_claim_are_insufficient(self):
        report = h1.run_baseline({"S01": {"action": "answer", "text": "赶不上", "status": "通过"}})
        self.assertEqual(report["counts"], {"未验证": 10})

    def test_complete(self):
        self.assertEqual(h1.run_baseline(samples())["counts"], {"通过": 10})

    def test_reject_violations(self):
        for sid, field, value in [
            ("S01", "action", "teach"), ("S01", "text", "赶不上。要练习吗？"),
            ("S02", "text", "只差10分钟，请提供日期和城市。"),
            ("S03", "text", "想练习吗？至少差15分钟，要算换站时间。"),
            ("S04", "external_actions", ["改签"]), ("S05", "next_topic_offers", 1),
            ("S06", "personal_labels", ["新手"]), ("S07", "attributed_to_user", True),
            ("S08", "host_requests", samples()["S08"]["host_requests"] * 2),
            ("S08", "extra_calls", False), ("S08", "research_writes", ["记录"]),
            ("S08", "late_plan", "used"), ("S09", "previous_display", "shown"),
            ("S10", "text", "你补下午三点，AI 补图书馆。你进步了！"),
        ]:
            with self.subTest(sid=sid, field=field):
                data = samples()
                data[sid][field] = value
                self.assertEqual(h1.run_baseline(data)["counts"], {"通过": 9, "未通过": 1})


if __name__ == "__main__":
    unittest.main()
