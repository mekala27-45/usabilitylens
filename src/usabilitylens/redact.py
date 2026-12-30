"""Redaction applied at ingest, before anything is stored or exported."""

from __future__ import annotations

import hashlib
import re

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[email]"),
    (re.compile(r"https?://\S*(?:token|signature|sig|key)=\S+", re.I), "[signed link]"),
    (re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{8,}", re.I), "Bearer [redacted]"),
    (re.compile(r"\b(?:password|passwd|secret|api[_-]?key|token)\s*[:=]\s*\S+", re.I), "[secret]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[card]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[id]"),
    (re.compile(r"(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}(?!\d)"), "[phone]"),
]


def redact(text: str) -> tuple[str, int]:
    count = 0
    out = text or ""
    for pattern, replacement in _PATTERNS:
        out, n = pattern.subn(replacement, out)
        count += n
    return out, count


def participant_code(raw: str) -> tuple[str, int]:
    """Keep short study codes such as P03. Hash anything that looks personal."""
    value = (raw or "").strip()
    if re.fullmatch(r"[A-Za-z]{1,3}-?\d{1,4}", value):
        return value.upper().replace("-", ""), 0
    if "@" in value or len(value.split()) > 1 or re.search(r"\d{7,}", value):
        digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:6]
        return f"P-{digest}", 1
    return value, 0
