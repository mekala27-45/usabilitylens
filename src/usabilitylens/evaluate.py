"""Labeled evaluation gates over the planted sample and edge cases."""

from __future__ import annotations

import json

from .analyze import analyze
from .export import to_html, to_json, to_markdown
from .ingest import parse_study
from .metrics import percentile, wilson
from .models import Refusal
from .sample import sample_json


def _refused(text: str, filename: str = "x.json") -> int:
    try:
        parse_study(text, filename)
    except Refusal as refusal:
        return len(refusal.problems)
    return 0


def run_eval() -> list[tuple[str, bool, str]]:
    gates: list[tuple[str, bool, str]] = []

    def gate(name: str, passed: bool, detail: str = "") -> None:
        gates.append((name, bool(passed), detail))

    report = analyze(parse_study(sample_json(), "sample.json"))
    tasks = {row["id"]: row for row in report["tasks"]}
    findings = report["findings"]

    gate("sample shape", report["participants"] == 8 and report["attempts"] == 32)
    gate("overall success", report["summary"]["overall_success_rate"] == 0.594,
         str(report["summary"]["overall_success_rate"]))
    gate("promo task weakest",
         tasks["apply-promo"]["success_rate"] == 0.25
         and tasks["apply-promo"]["adjusted_success_rate"] == 0.438
         and tasks["apply-promo"]["median_seconds"] == 82.0
         and tasks["apply-promo"]["target_ratio"] == 1.82)
    gate("find task metrics",
         tasks["find-product"]["success_rate"] == 0.75
         and tasks["find-product"]["median_seconds"] == 58.0
         and tasks["find-product"]["errors_per_attempt"] == 0.88)
    gate("checkout errors highest",
         tasks["checkout-pay"]["errors_total"] == 15
         and tasks["checkout-pay"]["satisfaction_mean"] == 3.0)
    gate("score and grade", report["score"]["score"] == 71.6
         and report["score"]["grade"] == "B", str(report["score"]))
    gate("four findings clustered", len(findings) == 4,
         ", ".join(f["title"] for f in findings))
    top = findings[0]
    gate("promo finding first",
         top["title"] == "Promo code field hidden behind a link"
         and top["participant_count"] == 6
         and top["mentions"] == 6
         and top["frequency_share"] == 0.75
         and top["severity_label"] == "major"
         and top["priority"] == 71.2, str(top["priority"]))
    gate("postcode cluster merged",
         findings[1]["participant_count"] == 3
         and findings[1]["theme"] == "errors"
         and findings[1]["severity_mean"] == 3.33)
    gate("theme classification",
         [f["theme"] for f in findings]
         == ["findability", "errors", "labeling", "performance"])
    gate("quote redacted", report["redactions"] == 1
         and "sam@example.com" not in to_json(report)
         and "[email]" in to_markdown(report))
    segments = {row["segment"]: row for row in report["segments"]}
    gate("segment split", segments["new"]["success_rate"] == 0.45
         and segments["returning"]["success_rate"] == 0.833)
    gate("recommendations ranked",
         len(report["recommendations"]) == 4
         and report["recommendations"][0]["issue"] == top["title"]
         and "success" in report["recommendations"][0]["metric_to_move"])
    gate("exports carry findings",
         top["title"] in to_html(report) and "<script" not in to_html(report))

    csv_text = (
        "participant,segment,task,task_name,target_seconds,outcome,seconds,"
        "errors,assists,satisfaction,issue,severity,quote\n"
        "P01,new,pay,Pay,60,success,1:10,1,0,4,Total unclear,2,Where is the total\n"
        "P02,new,pay,Pay,60,gave up,95,3,1,1,Total unclear,3,I cannot see the total\n"
        "P03,returning,pay,Pay,60,partial,80,2,1,2,,,\n")
    csv_report = analyze(parse_study(csv_text, "sessions.csv"))
    gate("csv ingest with clock time",
         csv_report["participants"] == 3
         and csv_report["tasks"][0]["median_seconds"] == 80.0
         and csv_report["findings"][0]["participant_count"] == 2)

    small = analyze(parse_study(json.dumps({
        "tasks": [{"id": "t", "name": "Task"}],
        "attempts": [{"participant": "P01", "task": "t", "outcome": "success"}],
    }), "small.json"))
    gate("small sample warned",
         any("fewer than 5" in w for w in small["warnings"])
         and small["tasks"][0]["warnings"])

    gate("wilson interval sane",
         wilson(0, 8)[0] == 0.0 and 0.3 < wilson(0, 8)[1] < 0.4
         and wilson(8, 8)[1] == 1.0)
    gate("percentile interpolation", percentile([10, 20, 30, 40], 90) == 37.0)

    bad = json.dumps({
        "tasks": [{"id": "pay", "name": "Pay"}],
        "attempts": [
            {"participant": "P01", "task": "nope", "outcome": "success"},
            {"participant": "P02", "task": "pay", "outcome": "maybe"},
            {"participant": "P03", "task": "pay", "outcome": "success",
             "seconds": -5, "satisfaction": 9},
            {"participant": "P03", "task": "pay", "outcome": "fail"},
        ],
    })
    gate("invalid study refused with all problems", _refused(bad) >= 4,
         f"{_refused(bad)} problems")
    gate("empty and binary refused",
         _refused("") == 1 and _refused("a\x00b") == 1)
    gate("csv missing column refused",
         _refused("participant,task\nP01,pay\n", "x.csv") == 1)
    return gates
