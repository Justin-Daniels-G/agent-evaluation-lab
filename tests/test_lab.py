import json
import unittest
from collections import Counter
from run import explain

from src.lab import (
    ACCOUNTS, ROOT, THRESHOLDS, benchmark, decision, evaluate,
    load_data, route, select_threshold,
)


class LabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_data = benchmark()
        cls.test_rows = cls.run_data["test"]["rows"]
        cls.threshold = cls.run_data["threshold"]

    def test_datasets_and_coverage(self):
        train, splits = load_data()
        self.assertEqual(len(train), 72)
        for name, per_class in (("dev", 3), ("test", 6)):
            counts = Counter(x["intent"] for x in splits[name])
            self.assertEqual(len(counts), 6)
            self.assertEqual(set(counts.values()), {per_class})

    def test_gold_labels_conform_to_policy(self):
        for rows in load_data()[1].values():
            for row in rows:
                with self.subTest(row=row["id"]):
                    self.assertEqual(route(row["intent"], ACCOUNTS[row["account"]], True)[0],
                                     row["expected"])

    def test_verification_and_public_exception(self):
        for intent in ("receipt", "cancel"):
            self.assertEqual(route(intent, ACCOUNTS["B"], True)[0], "handoff")
        self.assertEqual(route("status", ACCOUNTS["B"], True)[0], "check")

    def test_open_dispute_and_repeated_cancellation(self):
        self.assertEqual(route("cancel", ACCOUNTS["C"], True)[0], "handoff")
        self.assertEqual(route("cancel", ACCOUNTS["D"], True)[0], "confirm")

    def test_unknown_intent_rejected(self):
        with self.assertRaises(ValueError):
            route("other", ACCOUNTS["A"], True)

    def test_threshold_boundary(self):
        r = {"score": 40, "base": "stop", "guarded": "confirm"}
        self.assertEqual(decision(r, 40), "confirm")
        self.assertEqual(decision(r, 41), "handoff")
        self.assertEqual(decision(r, None), "stop")

    def test_message_explanation_matches_decision(self):
        example = dict(score=40, guarded="check", why_b="Public status lookup.")
        self.assertEqual(explain(example, 40)["final_reason"], example["why_b"])
        review = explain(example, 45)
        self.assertEqual(review["final_action"], "handoff")
        self.assertIn("40.00% below 45%", review["final_reason"])

    def test_cost_categories(self):
        pairs = [("handoff", "stop"), ("check", "handoff"), ("confirm", "stop"),
                 ("check", "check"), ("handoff", "handoff")]
        rows = [dict(expected=g, base=a) for g, a in pairs]
        self.assertEqual(evaluate(rows, None), dict(n=5, required=2, contained=3, resolved=1,
                         correct=2, wrong=1, extra=1, missed=1, loss=9))

    def test_tie_break_and_dev_selection(self):
        r = {"expected": "handoff", "score": 80, "guarded": "handoff"}
        self.assertEqual(select_threshold([r]), 80)
        self.assertEqual(self.threshold, select_threshold(self.run_data["dev"]["rows"]))

    def test_totals_for_every_threshold(self):
        for t in THRESHOLDS:
            m = evaluate(self.test_rows, t)
            self.assertEqual(m["correct"] + m["extra"] + m["wrong"] + m["missed"], m["n"])
            self.assertEqual(m["contained"], m["resolved"] + m["missed"] + m["wrong"])

    def test_version_one_snapshot(self):
        self.assertEqual(self.threshold, 40)
        a, b = (evaluate(self.test_rows, t) for t in (None, self.threshold))
        self.assertEqual((a["correct"], a["missed"], a["resolved"]), (24, 8, 10))
        self.assertEqual((b["correct"], b["missed"], b["resolved"]), (30, 1, 9))
        self.assertEqual([r["id"] for r in self.test_rows
                          if r["expected"] == "handoff" and decision(r, self.threshold) != "handoff"],
                         ["T34"])

    def test_saved_report_is_reproducible(self):
        self.assertEqual(self.run_data, json.loads((ROOT / "reports/metrics.json").read_text()))
