"""Core records for a usability study."""

from __future__ import annotations

from dataclasses import dataclass, field

OUTCOMES = ("success", "partial", "fail", "abandoned")


@dataclass
class TaskDef:
    id: str
    name: str
    goal: str = ""
    target_seconds: float | None = None


@dataclass
class IssueMention:
    title: str
    detail: str = ""
    severity: int | None = None
    source: str = "explicit"


@dataclass
class Attempt:
    participant: str
    segment: str
    task: str
    outcome: str
    seconds: float | None = None
    errors: int = 0
    assists: int = 0
    satisfaction: float | None = None
    notes: str = ""
    quotes: list[str] = field(default_factory=list)
    issues: list[IssueMention] = field(default_factory=list)


@dataclass
class Study:
    name: str
    product: str = ""
    tasks: dict[str, TaskDef] = field(default_factory=dict)
    attempts: list[Attempt] = field(default_factory=list)
    redactions: int = 0

    @property
    def participants(self) -> list[str]:
        seen: list[str] = []
        for attempt in self.attempts:
            if attempt.participant not in seen:
                seen.append(attempt.participant)
        return seen


class Refusal(Exception):
    """Input refused with every problem listed at once."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))
