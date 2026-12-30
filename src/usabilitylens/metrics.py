"""Task and study level metrics with honest small sample handling."""

from __future__ import annotations

import math
import statistics
from collections import defaultdict

from .models import Attempt, Study


def wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    if total == 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return (max(0.0, centre - spread), min(1.0, centre + spread))


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = pct / 100 * (len(ordered) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[int(rank)]
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def _round(value: float | None, digits: int = 3) -> float | None:
    return None if value is None else round(value, digits)


def task_metrics(study: Study, task_id: str, attempts: list[Attempt]) -> dict:
    task = study.tasks[task_id]
    total = len(attempts)
    counts = {name: sum(1 for a in attempts if a.outcome == name)
              for name in ("success", "partial", "fail", "abandoned")}
    # Partial completion counts as half a success in the adjusted rate,
    # the convention used in moderated study readouts.
    adjusted = (counts["success"] + 0.5 * counts["partial"]) / total if total else 0.0
    low, high = wilson(counts["success"], total)
    times = [a.seconds for a in attempts if a.seconds is not None]
    success_times = [a.seconds for a in attempts
                     if a.seconds is not None and a.outcome == "success"]
    median_time = statistics.median(times) if times else None
    target_ratio = None
    if median_time is not None and task.target_seconds:
        target_ratio = median_time / task.target_seconds
    satisfaction = [a.satisfaction for a in attempts if a.satisfaction is not None]
    errors = sum(a.errors for a in attempts)
    assists = sum(a.assists for a in attempts)
    warnings = []
    if total < 5:
        warnings.append("fewer than 5 attempts, treat rates as directional")
    if total and high - low > 0.5:
        warnings.append("wide confidence interval on success rate")
    if not times:
        warnings.append("no timings recorded")
    if not satisfaction:
        warnings.append("no satisfaction scores recorded")
    return {
        "id": task_id,
        "name": task.name,
        "goal": task.goal,
        "target_seconds": task.target_seconds,
        "attempts": total,
        "participants": len({a.participant for a in attempts}),
        "outcomes": counts,
        "success_rate": _round(counts["success"] / total if total else 0.0),
        "adjusted_success_rate": _round(adjusted),
        "success_ci95": [_round(low), _round(high)],
        "median_seconds": _round(median_time, 1),
        "mean_seconds": _round(statistics.fmean(times) if times else None, 1),
        "p90_seconds": _round(percentile(times, 90), 1),
        "median_success_seconds": _round(
            statistics.median(success_times) if success_times else None, 1),
        "target_ratio": _round(target_ratio, 2),
        "errors_total": errors,
        "errors_per_attempt": _round(errors / total if total else 0.0, 2),
        "assists_total": assists,
        "assists_per_attempt": _round(assists / total if total else 0.0, 2),
        "satisfaction_mean": _round(
            statistics.fmean(satisfaction) if satisfaction else None, 2),
        "satisfaction_n": len(satisfaction),
        "warnings": warnings,
    }


def segment_metrics(study: Study) -> list[dict]:
    by_segment: dict[str, list[Attempt]] = defaultdict(list)
    for attempt in study.attempts:
        by_segment[attempt.segment or "unspecified"].append(attempt)
    rows = []
    for segment in sorted(by_segment):
        attempts = by_segment[segment]
        total = len(attempts)
        rows.append({
            "segment": segment,
            "participants": len({a.participant for a in attempts}),
            "attempts": total,
            "success_rate": _round(
                sum(1 for a in attempts if a.outcome == "success") / total),
            "errors_per_attempt": _round(
                sum(a.errors for a in attempts) / total, 2),
            "median_seconds": _round(statistics.median(
                [a.seconds for a in attempts if a.seconds is not None])
                if any(a.seconds is not None for a in attempts) else None, 1),
        })
    return rows


def participant_metrics(study: Study) -> list[dict]:
    by_person: dict[str, list[Attempt]] = defaultdict(list)
    for attempt in study.attempts:
        by_person[attempt.participant].append(attempt)
    rows = []
    for person in sorted(by_person):
        attempts = by_person[person]
        rows.append({
            "participant": person,
            "segment": attempts[0].segment,
            "attempts": len(attempts),
            "successes": sum(1 for a in attempts if a.outcome == "success"),
            "errors": sum(a.errors for a in attempts),
            "assists": sum(a.assists for a in attempts),
            "total_seconds": _round(sum(a.seconds or 0 for a in attempts), 1),
        })
    return rows


def usability_score(task_rows: list[dict]) -> dict:
    """Weighted 0 to 100 score. Missing inputs drop out and weights rescale."""
    if not task_rows:
        return {"score": 0.0, "grade": "F", "parts": {}}
    parts: dict[str, tuple[float, float]] = {}
    adjusted = statistics.fmean(r["adjusted_success_rate"] for r in task_rows)
    parts["completion"] = (adjusted * 100, 0.45)
    ratios = [r["target_ratio"] for r in task_rows if r["target_ratio"] is not None]
    if ratios:
        # At target scores 100, twice target scores 50, half target caps at 100.
        parts["time_vs_target"] = (
            statistics.fmean(min(100.0, 100.0 / max(r, 0.01)) for r in ratios), 0.20)
    errors = statistics.fmean(r["errors_per_attempt"] for r in task_rows)
    parts["errors"] = (max(0.0, 100.0 - errors * 25.0), 0.20)
    satisfaction = [r["satisfaction_mean"] for r in task_rows
                    if r["satisfaction_mean"] is not None]
    if satisfaction:
        parts["satisfaction"] = (
            (statistics.fmean(satisfaction) - 1) / 4 * 100, 0.15)
    weight = sum(w for _, w in parts.values())
    score = sum(v * w for v, w in parts.values()) / weight
    grade = ("A" if score >= 85 else "B" if score >= 70 else
             "C" if score >= 55 else "D" if score >= 40 else "F")
    return {
        "score": round(score, 1),
        "grade": grade,
        "parts": {name: round(value, 1) for name, (value, _) in parts.items()},
    }
