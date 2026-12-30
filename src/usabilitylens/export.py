"""Text, Markdown, HTML, and JSON exports from one report object."""

from __future__ import annotations

import html
import json


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.0f}%"


def _num(value: object) -> str:
    return "n/a" if value is None else str(value)


def to_text(report: dict) -> str:
    lines = [
        f"{report['study']}" + (f" - {report['product']}" if report["product"] else ""),
        f"Participants {report['participants']}  Attempts {report['attempts']}  "
        f"Score {report['score']['score']} ({report['score']['grade']})  "
        f"Redactions {report['redactions']}",
        "",
        "Tasks",
    ]
    for row in report["tasks"]:
        lines.append(
            f"- {row['name']}: success {_pct(row['success_rate'])} "
            f"(adjusted {_pct(row['adjusted_success_rate'])}, "
            f"95% CI {_pct(row['success_ci95'][0])} to {_pct(row['success_ci95'][1])}), "
            f"median {_num(row['median_seconds'])}s"
            + (f" vs target {row['target_seconds']}s" if row["target_seconds"] else "")
            + f", errors/attempt {row['errors_per_attempt']}, "
            f"assists/attempt {row['assists_per_attempt']}, "
            f"satisfaction {_num(row['satisfaction_mean'])}/5")
        for warning in row["warnings"]:
            lines.append(f"  warning: {warning}")
    lines += ["", "Findings by priority"]
    for finding in report["findings"]:
        lines.append(
            f"{finding['rank']}. [{finding['severity_label']}] {finding['title']} "
            f"({finding['theme_label']}) priority {finding['priority']}, "
            f"{finding['participant_count']} participant(s) "
            f"({_pct(finding['frequency_share'])}), "
            f"severity {finding['severity_mean']}/4")
        for quote in finding["quotes"]:
            lines.append(f"   {quote['participant']}: {quote['quote']}")
    lines += ["", "Recommendations"]
    for rec in report["recommendations"]:
        lines.append(f"{rec['rank']}. {rec['issue']}: {rec['action']}")
        lines.append(f"   Move: {rec['metric_to_move']}. Validate: {rec['validation']}")
    for warning in report["warnings"]:
        lines.append(f"warning: {warning}")
    return "\n".join(lines) + "\n"


def to_markdown(report: dict) -> str:
    lines = [f"# {report['study']}", ""]
    if report["product"]:
        lines += [f"Product: {report['product']}", ""]
    lines += [
        f"Participants: {report['participants']} | Attempts: {report['attempts']} | "
        f"Usability score: {report['score']['score']} ({report['score']['grade']}) | "
        f"Redactions applied: {report['redactions']}",
        "",
        "## Tasks",
        "",
        "| Task | Success | Adjusted | 95% CI | Median s | Target s | Errors/att | Assists/att | Satisfaction |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in report["tasks"]:
        lines.append(
            f"| {row['name']} | {_pct(row['success_rate'])} | "
            f"{_pct(row['adjusted_success_rate'])} | "
            f"{_pct(row['success_ci95'][0])} to {_pct(row['success_ci95'][1])} | "
            f"{_num(row['median_seconds'])} | {_num(row['target_seconds'])} | "
            f"{row['errors_per_attempt']} | {row['assists_per_attempt']} | "
            f"{_num(row['satisfaction_mean'])} |")
    lines += ["", "## Findings", ""]
    for finding in report["findings"]:
        lines.append(
            f"### {finding['rank']}. {finding['title']}")
        lines.append(
            f"{finding['theme_label']} | severity {finding['severity_label']} "
            f"({finding['severity_mean']}/4) | priority {finding['priority']} | "
            f"{finding['participant_count']} participant(s), "
            f"{_pct(finding['frequency_share'])} of the study | "
            f"tasks: {', '.join(finding['tasks'])}")
        for quote in finding["quotes"]:
            lines.append(f"> {quote['quote']} ({quote['participant']})")
        lines.append("")
    lines += ["## Recommendations", ""]
    for rec in report["recommendations"]:
        lines.append(f"{rec['rank']}. **{rec['issue']}** - {rec['action']}")
        lines.append(f"   Evidence: {rec['evidence']}. "
                     f"Move: {rec['metric_to_move']}. "
                     f"Validate: {rec['validation']}")
    if report["warnings"]:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in report["warnings"]]
    return "\n".join(lines) + "\n"


def to_html(report: dict) -> str:
    esc = html.escape
    task_rows = "".join(
        f"<tr><td>{esc(r['name'])}</td><td>{_pct(r['success_rate'])}</td>"
        f"<td>{_pct(r['adjusted_success_rate'])}</td>"
        f"<td>{_num(r['median_seconds'])}</td>"
        f"<td>{r['errors_per_attempt']}</td>"
        f"<td>{_num(r['satisfaction_mean'])}</td></tr>"
        for r in report["tasks"])
    findings = "".join(
        f"<section><h3>{f['rank']}. {esc(f['title'])}</h3>"
        f"<p>{esc(f['theme_label'])} | severity {esc(f['severity_label'])} "
        f"| priority {f['priority']} | {f['participant_count']} participant(s)</p>"
        + "".join(f"<blockquote>{esc(q['quote'])} "
                  f"({esc(q['participant'])})</blockquote>" for q in f["quotes"])
        + "</section>"
        for f in report["findings"])
    recs = "".join(
        f"<li><strong>{esc(r['issue'])}</strong> - {esc(r['action'])} "
        f"Move: {esc(r['metric_to_move'])}.</li>"
        for r in report["recommendations"])
    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>{esc(report['study'])}</title></head><body>"
        f"<h1>{esc(report['study'])}</h1>"
        f"<p>Participants {report['participants']} | Attempts {report['attempts']} | "
        f"Score {report['score']['score']} ({report['score']['grade']})</p>"
        "<table><thead><tr><th>Task</th><th>Success</th><th>Adjusted</th>"
        "<th>Median s</th><th>Errors/att</th><th>Satisfaction</th></tr></thead>"
        f"<tbody>{task_rows}</tbody></table>"
        f"<h2>Findings</h2>{findings}<h2>Recommendations</h2><ol>{recs}</ol>"
        "</body></html>\n")


def to_json(report: dict) -> str:
    return json.dumps(report, indent=2) + "\n"
