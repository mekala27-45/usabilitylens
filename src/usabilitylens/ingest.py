"""Ingest study notes from JSON or CSV with full validation.

JSON shape:

{
  "study": {"name": "Checkout round 3", "product": "Shopfront"},
  "tasks": [{"id": "pay", "name": "Pay for the order", "target_seconds": 90}],
  "sessions": [{"participant": "P01", "segment": "new",
    "attempts": [{"task": "pay", "outcome": "success", "seconds": 74,
                  "errors": 1, "assists": 0, "satisfaction": 4,
                  "notes": "missed the promo field",
                  "quotes": ["I did not see where the code goes"],
                  "issues": [{"title": "Promo field hidden", "severity": 3}]}]}]
}

A flat top level "attempts" list with participant on each row also works.
CSV needs participant, task, outcome columns. Optional columns: segment,
seconds, errors, assists, satisfaction, notes, quote, issue, severity,
task_name, target_seconds. Tasks are inferred from CSV rows when no task
list is supplied.
"""

from __future__ import annotations

import csv
import io
import json
import re

from .models import OUTCOMES, Attempt, IssueMention, Refusal, Study, TaskDef
from .redact import participant_code, redact

_OUTCOME_ALIASES = {
    "success": "success", "succeeded": "success", "complete": "success",
    "completed": "success", "pass": "success", "passed": "success",
    "partial": "partial", "partially": "partial", "assisted": "partial",
    "fail": "fail", "failed": "fail", "failure": "fail",
    "abandoned": "abandoned", "gave up": "abandoned", "quit": "abandoned",
    "timeout": "abandoned",
}


def _clean(text: object, study: Study) -> str:
    value, count = redact(str(text or ""))
    study.redactions += count
    return value.strip()


def _number(value: object, label: str, problems: list[str],
            minimum: float = 0) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        problems.append(f"{label} is not a number: {value!r}")
        return None
    if number < minimum:
        problems.append(f"{label} must be at least {minimum}: {value!r}")
        return None
    return number


def _count(value: object, label: str, problems: list[str]) -> int:
    number = _number(value, label, problems)
    if number is None:
        return 0
    if number != int(number):
        problems.append(f"{label} must be a whole number: {value!r}")
        return 0
    return int(number)


def _parse_seconds(value: object, label: str, problems: list[str]) -> float | None:
    """Accept plain seconds or mm:ss and hh:mm:ss clock forms."""
    if isinstance(value, str) and ":" in value:
        parts = value.strip().split(":")
        try:
            numbers = [float(p) for p in parts]
        except ValueError:
            problems.append(f"{label} is not a valid time: {value!r}")
            return None
        if len(numbers) == 2:
            return numbers[0] * 60 + numbers[1]
        if len(numbers) == 3:
            return numbers[0] * 3600 + numbers[1] * 60 + numbers[2]
        problems.append(f"{label} is not a valid time: {value!r}")
        return None
    return _number(value, label, problems)


def _build_attempt(study: Study, raw: dict, participant: str, segment: str,
                   label: str, problems: list[str],
                   strict_tasks: bool = False) -> Attempt | None:
    task_id = str(raw.get("task") or raw.get("task_id") or "").strip()
    if not task_id:
        problems.append(f"{label} has no task")
        return None
    if strict_tasks and task_id not in study.tasks:
        problems.append(f"{label} names unknown task {task_id!r}")
        return None
    if task_id not in study.tasks:
        study.tasks[task_id] = TaskDef(
            id=task_id,
            name=str(raw.get("task_name") or task_id).strip(),
            target_seconds=_number(raw.get("target_seconds"),
                                   f"{label} target_seconds", problems, 1),
        )
    outcome_raw = str(raw.get("outcome") or "").strip().lower()
    outcome = _OUTCOME_ALIASES.get(outcome_raw)
    if outcome is None:
        problems.append(
            f"{label} outcome must be one of {', '.join(OUTCOMES)}: {outcome_raw!r}")
        return None
    satisfaction = _number(raw.get("satisfaction"), f"{label} satisfaction", problems)
    if satisfaction is not None and not 1 <= satisfaction <= 5:
        problems.append(f"{label} satisfaction must be between 1 and 5: {satisfaction}")
        satisfaction = None
    quotes_raw = raw.get("quotes") or ([raw["quote"]] if raw.get("quote") else [])
    if isinstance(quotes_raw, str):
        quotes_raw = [quotes_raw]
    issues: list[IssueMention] = []
    issues_raw = raw.get("issues") or ([raw["issue"]] if raw.get("issue") else [])
    if isinstance(issues_raw, (str, dict)):
        issues_raw = [issues_raw]
    for entry in issues_raw:
        if isinstance(entry, dict):
            title = _clean(entry.get("title") or entry.get("name"), study)
            detail = _clean(entry.get("detail") or entry.get("description"), study)
            severity = entry.get("severity", raw.get("severity"))
        else:
            title, detail, severity = _clean(entry, study), "", raw.get("severity")
        if not title:
            problems.append(f"{label} has an issue with no title")
            continue
        sev = None
        if severity not in (None, ""):
            sev_num = _number(severity, f"{label} issue severity", problems)
            if sev_num is not None:
                if sev_num != int(sev_num) or not 1 <= sev_num <= 4:
                    problems.append(
                        f"{label} issue severity must be a whole number 1 to 4")
                else:
                    sev = int(sev_num)
        issues.append(IssueMention(title=title, detail=detail, severity=sev))
    return Attempt(
        participant=participant,
        segment=_clean(segment, study),
        task=task_id,
        outcome=outcome,
        seconds=_parse_seconds(raw.get("seconds", raw.get("time_seconds")),
                               f"{label} seconds", problems),
        errors=_count(raw.get("errors"), f"{label} errors", problems),
        assists=_count(raw.get("assists"), f"{label} assists", problems),
        satisfaction=satisfaction,
        notes=_clean(raw.get("notes") or raw.get("note"), study),
        quotes=[q for q in (_clean(q, study) for q in quotes_raw) if q],
        issues=issues,
    )


def _finish(study: Study, problems: list[str]) -> Study:
    seen: set[tuple[str, str]] = set()
    for attempt in study.attempts:
        key = (attempt.participant, attempt.task)
        if key in seen:
            problems.append(
                f"duplicate attempt for participant {attempt.participant} "
                f"on task {attempt.task}")
        seen.add(key)
    if not study.attempts and not problems:
        problems.append("study has no attempts")
    if problems:
        raise Refusal(problems)
    return study


def parse_json(text: str) -> Study:
    problems: list[str] = []
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise Refusal([f"invalid JSON: {exc}"]) from exc
    if not isinstance(data, dict):
        raise Refusal(["top level JSON must be an object"])
    meta = data.get("study") or {}
    if not isinstance(meta, dict):
        problems.append("study must be an object")
        meta = {}
    study = Study(name=str(meta.get("name") or data.get("name") or "Usability study"),
                  product=str(meta.get("product") or data.get("product") or ""))
    for index, raw_task in enumerate(data.get("tasks") or []):
        if not isinstance(raw_task, dict) or not raw_task.get("id"):
            problems.append(f"tasks[{index}] needs an id")
            continue
        task_id = str(raw_task["id"]).strip()
        if task_id in study.tasks:
            problems.append(f"duplicate task id {task_id!r}")
            continue
        study.tasks[task_id] = TaskDef(
            id=task_id,
            name=str(raw_task.get("name") or task_id).strip(),
            goal=_clean(raw_task.get("goal"), study),
            target_seconds=_number(raw_task.get("target_seconds"),
                                   f"task {task_id} target_seconds", problems, 1),
        )
    rows: list[tuple[dict, str, str, str]] = []
    for s_index, session in enumerate(data.get("sessions") or []):
        if not isinstance(session, dict):
            problems.append(f"sessions[{s_index}] must be an object")
            continue
        participant_raw = str(session.get("participant") or "").strip()
        if not participant_raw:
            problems.append(f"sessions[{s_index}] has no participant")
            continue
        participant, count = participant_code(participant_raw)
        study.redactions += count
        segment = str(session.get("segment") or "")
        for a_index, raw in enumerate(session.get("attempts") or []):
            if isinstance(raw, dict):
                rows.append((raw, participant, segment,
                             f"sessions[{s_index}].attempts[{a_index}]"))
            else:
                problems.append(f"sessions[{s_index}].attempts[{a_index}] must be an object")
    for a_index, raw in enumerate(data.get("attempts") or []):
        if not isinstance(raw, dict):
            problems.append(f"attempts[{a_index}] must be an object")
            continue
        participant_raw = str(raw.get("participant") or "").strip()
        if not participant_raw:
            problems.append(f"attempts[{a_index}] has no participant")
            continue
        participant, count = participant_code(participant_raw)
        study.redactions += count
        rows.append((raw, participant, str(raw.get("segment") or ""),
                     f"attempts[{a_index}]"))
    strict_tasks = bool(data.get("tasks"))
    for raw, participant, segment, label in rows:
        attempt = _build_attempt(study, raw, participant, segment, label,
                                 problems, strict_tasks)
        if attempt is not None:
            study.attempts.append(attempt)
    return _finish(study, problems)


def parse_csv(text: str) -> Study:
    problems: list[str] = []
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise Refusal(["CSV has no header row"])
    headers = {re.sub(r"[^a-z]", "", h.lower()): h for h in reader.fieldnames if h}
    for required in ("participant", "task", "outcome"):
        if required not in headers:
            problems.append(f"CSV is missing the {required} column")
    if problems:
        raise Refusal(problems)
    study = Study(name="Usability study")
    for index, row in enumerate(reader, start=2):
        if not row or all(not (v or "").strip() for v in row.values()):
            continue
        raw = {re.sub(r"[^a-z_]", "", (k or "").lower().replace(" ", "_")): v
               for k, v in row.items() if k}
        participant_raw = str(raw.get("participant") or "").strip()
        if not participant_raw:
            problems.append(f"row {index} has no participant")
            continue
        participant, count = participant_code(participant_raw)
        study.redactions += count
        attempt = _build_attempt(study, raw, participant,
                                 str(raw.get("segment") or ""),
                                 f"row {index}", problems)
        if attempt is not None:
            study.attempts.append(attempt)
    return _finish(study, problems)


def parse_study(text: str, filename: str = "") -> Study:
    stripped = text.strip()
    if not stripped:
        raise Refusal(["input is empty"])
    if "\x00" in text:
        raise Refusal(["input looks binary, expected JSON or CSV text"])
    if filename.lower().endswith(".csv") or not stripped.startswith("{"):
        return parse_csv(text)
    return parse_json(text)
