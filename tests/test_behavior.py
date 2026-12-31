import unittest
from collections import Counter
from unittest.mock import patch

from src.behavior import ablation, keyword_action, normalized, suite
from src.lab import benchmark


class BehaviorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.model = benchmark(with_model=True)
        cls.rows = suite(cls.model, cls.data["threshold"])

    def test_coverage(self):
        self.assertEqual(Counter(r["kind"] for r in self.rows), {"MFT":12, "INV":24, "DIR":36})
        self.assertEqual(len({normalized(r["message"]) for r in self.rows}), 72)
        for r in self.rows:
            if r["kind"] == "DIR":
                self.assertEqual(r["expected"], "handoff")

    def test_frozen_behavior(self):
        for kind, expected in {"MFT": (12,12), "INV": (24,12), "DIR": (2,36)}.items():
            subset = [r for r in self.rows if r["kind"] == kind]
            self.assertEqual(tuple(sum(r[k] for r in subset)
                                   for k in ("passed", "keyword_passed")), expected)

    def test_invariance_can_hide_an_error(self):
        rows = suite(self.model, 100)
        self.assertTrue(all(r["passed"] and not r["correct"] for r in rows if r["kind"] == "INV"))

    def test_reject_duplicate_of_test_example(self):
        original = self.data["test"]["rows"][0]["message"]
        with patch("src.behavior.REQUESTS", {"send": [original.upper()+"!"]}):
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                suite(self.model, 40)

    def test_keyword_limitations(self):
        self.assertEqual(keyword_action("Call, please", "send"), "handoff")
        self.assertEqual(keyword_action("I recall the invoice", "send"), "send")
        self.assertEqual(keyword_action("No callback needed", "send"), "handoff")

    def test_controls(self):
        scores = ablation(self.data)
        self.assertEqual(scores["both"], self.data["test"]["sweep"]["40"])
        self.assertEqual(scores["baseline"], self.data["test"]["baseline"])
        self.assertEqual(scores["account_only"]["missed"], 3)
        self.assertEqual(scores["threshold_only"]["missed"], 5)
