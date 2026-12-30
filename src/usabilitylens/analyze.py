"""Assemble the full study report from metrics, findings, and advice."""

from __future__ import annotations

from collections import defaultdict

from .issues import cluster_issues
from .metrics import (participant_metrics, segment_metrics, task_metrics,
                      usability_score)
from .models import Study
from .recommend import recommendations


def analyze(study: Study) -> dict:
    by_task: dict[str, list] = defaultdict(list)
    for attempt in study.attempts:
        by_task[attempt.task].append(attempt)
    task_rows = [task_metrics(study, task_id, by_task.get(task_id, []))
                 for task_id in study.tasks]
    findings = cluster_issues(study, task_rows)
    score = usability_score(task_rows)
    total = len(study.attempts)
    warnings = []
    if len(study.participants) < 5:
        warnings.append(
            "fewer than 5 participants: findings are directional, "
            "frequency shares swing on one person")
    unattempted = [row["name"] for row in task_rows if row["attempts"] == 0]
    if unattempted:
        warnings.append("tasks with no attempts: " + ", ".join(unattempted))
    return {
        "study": study.name,
        "product": study.product,
        "participants": len(study.participants),
        "participant_codes": study.participants,
        "attempts": total,
        "tasks": task_rows,
        "segments": segment_metrics(study),
        "participant_rows": participant_metrics(study),
        "score": score,
        "findings": findings,
        "recommendations": recommendations(findings, task_rows),
        "redactions": study.redactions,
        "warnings": warnings,
        "summary": {
            "overall_success_rate": round(
                sum(1 for a in study.attempts if a.outcome == "success") / total, 3)
            if total else 0.0,
            "errors_total": sum(a.errors for a in study.attempts),
            "assists_total": sum(a.assists for a in study.attempts),
            "findings": len(findings),
            "critical_or_major": sum(
                1 for f in findings if f["severity_label"] in ("critical", "major")),
        },
    }
