import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from usabilitylens.analyze import analyze
from usabilitylens.cli import main
from usabilitylens.evaluate import run_eval
from usabilitylens.export import to_html, to_json, to_markdown, to_text
from usabilitylens.ingest import parse_study
from usabilitylens.issues import classify
from usabilitylens.metrics import percentile, usability_score, wilson
from usabilitylens.models import Refusal
from usabilitylens.redact import participant_code, redact
from usabilitylens.sample import sample_json


class IngestTests(unittest.TestCase):
    def test_sample_parses(self):
        study = parse_study(sample_json(), "sample.json")
        self.assertEqual(len(study.participants), 8)
        self.assertEqual(len(study.attempts), 32)
        self.assertEqual(len(study.tasks), 4)

    def test_outcome_aliases_and_clock_time(self):
        study = parse_study(
            "participant,task,outcome,seconds\n"
            "P01,pay,completed,1:30\nP02,pay,gave up,45\n", "x.csv")
        self.assertEqual([a.outcome for a in study.attempts],
                         ["success", "abandoned"])
        self.assertEqual(study.attempts[0].seconds, 90.0)

    def test_refusal_lists_every_problem(self):
        bad = json.dumps({"tasks": [{"id": "pay"}],
                          "attempts": [
                              {"participant": "P01", "task": "pay",
                               "outcome": "success", "errors": 1.5},
                              {"participant": "P02", "task": "pay",
                               "outcome": "success", "assists": -1},
                          ]})
        with self.assertRaises(Refusal) as ctx:
            parse_study(bad, "x.json")
        self.assertGreaterEqual(len(ctx.exception.problems), 2)

    def test_duplicate_attempt_refused(self):
        bad = json.dumps({"attempts": [
            {"participant": "P01", "task": "pay", "outcome": "success"},
            {"participant": "P01", "task": "pay", "outcome": "fail"}]})
        with self.assertRaises(Refusal):
            parse_study(bad, "x.json")

    def test_personal_participant_hashed(self):
        code, count = participant_code("sam@example.com")
        self.assertTrue(code.startswith("P-"))
        self.assertEqual(count, 1)
        self.assertEqual(participant_code("p03"), ("P03", 0))

    def test_redaction(self):
        text, count = redact("mail sam@example.com or call 555-123-4567")
        self.assertNotIn("sam@example.com", text)
        self.assertNotIn("555-123-4567", text)
        self.assertEqual(count, 2)


class MetricTests(unittest.TestCase):
    def setUp(self):
        self.report = analyze(parse_study(sample_json(), "sample.json"))

    def test_task_rows(self):
        tasks = {r["id"]: r for r in self.report["tasks"]}
        self.assertEqual(tasks["apply-promo"]["outcomes"],
                         {"success": 2, "partial": 3, "fail": 2, "abandoned": 1})
        self.assertEqual(tasks["track-order"]["satisfaction_mean"], 4.0)

    def test_wilson_bounds(self):
        low, high = wilson(6, 8)
        self.assertLess(low, 0.75)
        self.assertGreater(high, 0.75)

    def test_percentile(self):
        self.assertEqual(percentile([5], 90), 5)
        self.assertIsNone(percentile([], 90))

    def test_score_rescales_without_targets(self):
        rows = [{"adjusted_success_rate": 1.0, "target_ratio": None,
                 "errors_per_attempt": 0.0, "satisfaction_mean": None}]
        self.assertEqual(usability_score(rows)["score"], 100.0)


class IssueTests(unittest.TestCase):
    def setUp(self):
        self.report = analyze(parse_study(sample_json(), "sample.json"))

    def test_classify_themes(self):
        self.assertEqual(classify("Search results slow to load"), "performance")
        self.assertEqual(classify("Delivery status label confusing"), "labeling")
        self.assertEqual(classify("Promo code field hidden"), "findability")

    def test_priority_order(self):
        priorities = [f["priority"] for f in self.report["findings"]]
        self.assertEqual(priorities, sorted(priorities, reverse=True))

    def test_quotes_attached_and_redacted(self):
        quotes = [q["quote"] for f in self.report["findings"] for q in f["quotes"]]
        self.assertTrue(any("[email]" in q for q in quotes))
        self.assertFalse(any("@" in q for q in quotes))

    def test_recommendation_shape(self):
        for rec in self.report["recommendations"]:
            self.assertTrue(rec["action"])
            self.assertTrue(rec["metric_to_move"])
            self.assertTrue(rec["validation"])


class ExportAndCliTests(unittest.TestCase):
    def setUp(self):
        self.report = analyze(parse_study(sample_json(), "sample.json"))

    def test_exports(self):
        self.assertIn("Promo code field hidden", to_text(self.report))
        self.assertIn("| Task |", to_markdown(self.report))
        self.assertNotIn("<script", to_html(self.report))
        self.assertEqual(json.loads(to_json(self.report))["participants"], 8)

    def test_html_escapes(self):
        study = parse_study(json.dumps({"attempts": [
            {"participant": "P01", "task": "t", "outcome": "fail",
             "issues": [{"title": "<b>broken</b> label", "severity": 3}]}]}),
            "x.json")
        self.assertIn("&lt;b&gt;", to_html(analyze(study)))

    def test_eval_gates_pass(self):
        gates = run_eval()
        self.assertTrue(all(passed for _, passed, _ in gates),
                        [name for name, passed, _ in gates if not passed])

    def test_cli_demo_and_eval(self):
        self.assertEqual(main(["demo"]), 0)
        self.assertEqual(main(["eval"]), 0)


if __name__ == "__main__":
    unittest.main()
