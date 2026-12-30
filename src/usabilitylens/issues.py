"""Issue extraction, theme classification, clustering, and severity.

Explicit issues from the notes are the primary signal. Note sentences with
clear problem cues add mentions too, deduplicated per attempt and theme so
one struggle is never counted twice. Mentions cluster inside a theme when
their title tokens overlap, which folds wording variants of the same
problem into one finding with a participant frequency.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter, defaultdict

from .models import Attempt, Study

THEMES: dict[str, tuple[str, tuple[str, ...]]] = {
    "findability": ("Findability and navigation", (
        "find", "found", "locate", "hidden", "buried", "search", "menu",
        "navigation", "where", "missed", "overlooked", "scroll")),
    "labeling": ("Labels and terminology", (
        "label", "wording", "term", "called", "name", "confusing text",
        "unclear", "jargon", "means", "rename")),
    "feedback": ("Feedback and status", (
        "feedback", "confirmation", "confirm", "status", "progress",
        "spinner", "loading", "saved", "whether it worked", "no message")),
    "errors": ("Error handling and recovery", (
        "error", "invalid", "rejected", "failed", "validation", "form",
        "field", "required", "format", "retry", "stuck")),
    "performance": ("Performance and waiting", (
        "slow", "wait", "waiting", "lag", "timeout", "took forever",
        "performance", "delay")),
    "workflow": ("Workflow and steps", (
        "steps", "step", "flow", "order", "sequence", "back", "restart",
        "again", "repeat", "too many", "checkout flow")),
    "trust": ("Trust, privacy, and cost clarity", (
        "price", "cost", "fee", "charge", "privacy", "trust", "card",
        "payment", "surprise", "total", "discount", "promo")),
    "accessibility": ("Accessibility", (
        "contrast", "small text", "tiny", "screen reader", "keyboard",
        "focus", "tap target", "color", "colour", "read")),
    "visual": ("Visual hierarchy", (
        "button", "looks clickable", "not clickable", "greyed", "grayed",
        "disabled", "hierarchy", "cluttered", "busy", "icon")),
}

_PROBLEM_CUES = (
    "could not", "couldn't", "cannot", "can't", "did not see", "didn't see",
    "missed", "confused", "confusing", "unclear", "stuck", "frustrated",
    "gave up", "error", "failed", "hidden", "hard to", "struggled",
    "overlooked", "expected", "surprised",
)

_STOP = set("the a an and or to of in on for with was were is are it this that "
            "they participant user users page screen when then but not no".split())

_SEVERITY_LABELS = {1: "cosmetic", 2: "minor", 3: "major", 4: "critical"}


def classify(text: str) -> str:
    lowered = text.lower()
    best, best_score = "workflow", 0
    strong = {"slow", "waiting", "error", "hidden", "confusing", "blocked"}
    for theme, (_, keywords) in THEMES.items():
        score = sum(2 if " " in kw or kw in strong else 1
                    for kw in keywords if kw in lowered)
        if score > best_score:
            best, best_score = theme, score
    return best


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in _STOP}


def _infer_severity(attempt: Attempt, text: str) -> int:
    lowered = text.lower()
    if attempt.outcome in ("fail", "abandoned") or any(
            cue in lowered for cue in ("blocked", "gave up", "could not finish",
                                       "cannot complete", "data loss")):
        return 4
    if attempt.outcome == "partial" or attempt.assists >= 1 or attempt.errors >= 3:
        return 3
    if attempt.errors >= 1 or any(
            cue in lowered for cue in ("confused", "missed", "hidden", "stuck")):
        return 2
    return 1


def extract_mentions(study: Study) -> list[dict]:
    mentions: list[dict] = []
    for attempt in study.attempts:
        themes_seen: set[str] = set()
        for issue in attempt.issues:
            theme = classify(f"{issue.title} {issue.detail}")
            themes_seen.add(theme)
            mentions.append({
                "title": issue.title,
                "detail": issue.detail,
                "theme": theme,
                "severity": issue.severity or _infer_severity(
                    attempt, f"{issue.title} {issue.detail}"),
                "participant": attempt.participant,
                "task": attempt.task,
                "outcome": attempt.outcome,
                "source": "explicit",
            })
        for sentence in re.split(r"(?<=[.!?])\s+", attempt.notes):
            lowered = sentence.lower()
            if len(sentence.strip()) < 12:
                continue
            if not any(cue in lowered for cue in _PROBLEM_CUES):
                continue
            theme = classify(sentence)
            if theme in themes_seen:
                continue
            themes_seen.add(theme)
            mentions.append({
                "title": sentence.strip().rstrip("."),
                "detail": "",
                "theme": theme,
                "severity": _infer_severity(attempt, sentence),
                "participant": attempt.participant,
                "task": attempt.task,
                "outcome": attempt.outcome,
                "source": "notes",
            })
    return mentions


def cluster_issues(study: Study, task_rows: list[dict]) -> list[dict]:
    mentions = extract_mentions(study)
    total_participants = max(1, len(study.participants))
    failure_share = {row["id"]: 1 - row["adjusted_success_rate"]
                     for row in task_rows}
    clusters: list[dict] = []
    for mention in mentions:
        tokens = _tokens(mention["title"])
        placed = None
        for cluster in clusters:
            if cluster["theme"] != mention["theme"]:
                continue
            union = tokens | cluster["tokens"]
            overlap = len(tokens & cluster["tokens"]) / len(union) if union else 0
            if overlap >= 0.30 or (tokens and tokens <= cluster["tokens"]):
                placed = cluster
                break
        if placed is None:
            placed = {"theme": mention["theme"], "tokens": set(tokens),
                      "mentions": []}
            clusters.append(placed)
        placed["tokens"] |= tokens
        placed["mentions"].append(mention)

    quotes_by_task: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for attempt in study.attempts:
        for quote in attempt.quotes:
            quotes_by_task[attempt.task].append((attempt.participant, quote))

    findings = []
    for cluster in clusters:
        group = cluster["mentions"]
        participants = sorted({m["participant"] for m in group})
        tasks = sorted({m["task"] for m in group})
        titles = Counter(m["title"] for m in group)
        title = titles.most_common(1)[0][0]
        severity_mean = statistics.fmean(m["severity"] for m in group)
        severity_max = max(m["severity"] for m in group)
        frequency_share = len(participants) / total_participants
        task_risk = statistics.fmean(failure_share.get(t, 0) for t in tasks)
        priority = round(min(100.0,
                             45 * severity_mean / 4
                             + 35 * frequency_share
                             + 20 * task_risk), 1)
        theme_quotes = []
        seen_quotes: set[str] = set()
        for task in tasks:
            for participant, quote in quotes_by_task.get(task, []):
                if participant in participants and quote not in seen_quotes:
                    if classify(quote) == cluster["theme"] or not theme_quotes:
                        theme_quotes.append(
                            {"participant": participant, "quote": quote})
                        seen_quotes.add(quote)
                if len(theme_quotes) >= 3:
                    break
        findings.append({
            "title": title,
            "theme": cluster["theme"],
            "theme_label": THEMES[cluster["theme"]][0],
            "mentions": len(group),
            "participants": participants,
            "participant_count": len(participants),
            "frequency_share": round(frequency_share, 3),
            "tasks": tasks,
            "severity_mean": round(severity_mean, 2),
            "severity_max": severity_max,
            "severity_label": _SEVERITY_LABELS[round(severity_mean)],
            "priority": priority,
            "outcomes": dict(Counter(m["outcome"] for m in group)),
            "quotes": theme_quotes[:3],
        })
    findings.sort(key=lambda f: (-f["priority"], -f["participant_count"], f["title"]))
    for index, finding in enumerate(findings, start=1):
        finding["rank"] = index
    return findings
