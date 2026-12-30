"""Ranked recommendations tied to findings and the metric each should move."""

from __future__ import annotations

_PLAYBOOK: dict[str, tuple[str, str, str]] = {
    "findability": (
        "Surface the hidden entry point where people first look, and mirror "
        "it in search results with the words participants used.",
        "adjusted success rate and median time on the affected task",
        "Five participant retest of the same task, pass bar set before the fix ships."),
    "labeling": (
        "Rename the label to the participant wording captured in quotes, and "
        "add a one line helper where the old term must stay.",
        "errors per attempt and satisfaction on the affected task",
        "First click test on the renamed label against the old one."),
    "feedback": (
        "Confirm every state change in place: what happened, what it means, "
        "and what happens next, without a page reload.",
        "assists per attempt and repeat submissions",
        "Retest with a think aloud prompt on whether the action worked."),
    "errors": (
        "Validate inline at the field, keep entered values on failure, and "
        "write the fix into the message instead of naming the rule.",
        "errors per attempt and task failure share",
        "Seeded error retest: same invalid inputs, count recoveries without help."),
    "performance": (
        "Show progress within a second, keep the layout stable while waiting, "
        "and cache the slow step so a retry is instant.",
        "median and p90 task time against target",
        "Timed retest on a throttled connection profile."),
    "workflow": (
        "Cut or merge steps, preserve progress when people go back, and let "
        "the flow resume instead of restart.",
        "abandonment share and median task time",
        "Retest the full flow end to end, not the changed screen alone."),
    "trust": (
        "Show the full cost and the reason for each charge before commitment, "
        "with discounts and fees itemised in the same view.",
        "completion rate and trust related quotes in the next round",
        "Retest with price sensitive segment participants first."),
    "accessibility": (
        "Fix contrast, target size, and focus order to the standard, then "
        "verify with keyboard only and a screen reader pass.",
        "task success for assistive technology participants",
        "Moderated session with keyboard and screen reader users."),
    "visual": (
        "Make the primary action unmistakably interactive and demote "
        "competing elements until the hierarchy reads in one glance.",
        "first click accuracy and time to first action",
        "Five second test plus first click test on the revised screen."),
}


def recommendations(findings: list[dict], task_rows: list[dict]) -> list[dict]:
    task_names = {row["id"]: row["name"] for row in task_rows}
    out = []
    for finding in findings[:8]:
        action, metric, validation = _PLAYBOOK[finding["theme"]]
        tasks = ", ".join(task_names.get(t, t) for t in finding["tasks"])
        out.append({
            "rank": finding["rank"],
            "issue": finding["title"],
            "theme_label": finding["theme_label"],
            "priority": finding["priority"],
            "severity_label": finding["severity_label"],
            "evidence": (
                f"{finding['participant_count']} participant(s), "
                f"{finding['mentions']} mention(s), tasks: {tasks}"),
            "action": action,
            "metric_to_move": metric,
            "validation": validation,
        })
    return out
