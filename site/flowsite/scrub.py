"""Scrub gate: nothing that looks like a credential or personal data gets served.

The rules match the clue2app.ai docs sync (scripts/sync-cli-flows.js in clue2solve/clue2app.ai),
so a flow that passes there passes here. A finding is reported as file, line and rule only:
the matched text is never logged or returned.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    rule: str

    def __str__(self) -> str:  # what gets logged: never the matched text
        return f"{self.file}:{self.line} {self.rule}"


def _looks_generated(match: str) -> bool:
    """Only values that look generated (digits mixed with letters, or mixed case) count.

    Keeps names like "binding secret: chat-llm-binding" from tripping the gate.
    """
    value = re.split(r"[:=]\s*[\"']?", match)[-1]
    if re.search(r"\d", value) and re.search(r"[A-Za-z]", value):
        return True
    return bool(re.search(r"[a-z]", value) and re.search(r"[A-Z]", value))


Rule = Tuple[str, "re.Pattern[str]", Optional[Callable[[str], bool]]]

RULES: List[Rule] = [
    ("JWT", re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}"), None),
    ("JWT-like token", re.compile(r"eyJ[A-Za-z0-9_-]{16,}"), None),
    ("CLI login URL", re.compile(r"/cli-login\?code=[^\s\"']*"), None),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"), None),
    ("clue2app support token", re.compile(r"\bc2a-support-(?!REPLACE-ME\b)(?!<)[A-Za-z0-9_-]{12,}"), None),
    ("API key", re.compile(r"\b(?:sk|gsk|rk|pk)[-_](?:live_|test_|proj-|ant-)?[A-Za-z0-9_-]{20,}"), None),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"), None),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), None),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}"), None),
    ("Bearer token", re.compile(r"\bbearer\s+[A-Za-z0-9._~+/-]{20,}=*", re.I), None),
    (
        "secret assignment",
        re.compile(
            r"\b(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|aws_secret_access_key)"
            r"[\"']?\s*[:=]\s*[\"']?(?!<|\{\{|\*{3}|REPLACE)[A-Za-z0-9/_+=.-]{16,}",
            re.I,
        ),
        _looks_generated,
    ),
    ("email address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), None),
    ("AWS account ID", re.compile(r"(?<![\d.])\d{12}(?![\d.])"), None),
    ("ARN", re.compile(r"\barn:aws[a-z-]*:[^\s\"',]*"), None),
    ("private key", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"), None),
    (
        "connection string",
        re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|rediss?|amqps?|sqlserver|jdbc:[a-z]+)"
            r"://(?!<redacted>)[^\s\"']+"
        ),
        None,
    ),
    (
        "connection string",
        re.compile(r"\b(?:Server|Data Source|Host)=[^;\n]+;[^\n]*\b(?:Password|Pwd)=[^;\s]+", re.I),
        None,
    ),
]

# Matches that are known-safe and would otherwise trip a rule.
ALLOW = [
    re.compile(r"^git@(?:github|gitlab|bitbucket)\.(?:com|org)$", re.I),  # SSH remotes, not people
    re.compile(r"@example\.(?:com|org|net)$", re.I),
]


def scan(label: str, text: str) -> List[Finding]:
    """Every rule hit in `text`, as (file, line, rule). Empty means clean."""
    findings: List[Finding] = []
    for name, pattern, looks_real in RULES:
        for m in pattern.finditer(text):
            hit = m.group(0)
            if any(a.search(hit) for a in ALLOW):
                continue
            if looks_real and not looks_real(hit):
                continue
            findings.append(Finding(label, text.count("\n", 0, m.start()) + 1, name))
    return findings


ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]")


def strip_ansi(s: str) -> str:
    return ANSI.sub("", s)


def cast_visible_text(raw: str) -> str:
    """What a cast shows: header title + output + marker labels, ANSI stripped.

    Raises ValueError when the cast isn't valid asciicast JSON lines.
    """
    lines = [ln for ln in raw.split("\n") if ln.strip()]
    if not lines:
        raise ValueError("empty cast")
    header = json.loads(lines[0])
    if not isinstance(header, dict):
        raise ValueError("cast header is not an object")
    parts = [str(header.get("title") or "")]
    for line in lines[1:]:
        ev = json.loads(line)
        if isinstance(ev, list) and len(ev) >= 3 and ev[1] in ("o", "m"):
            parts.append(str(ev[2]))
    return strip_ansi("".join(parts)).replace("\r\n", "\n").replace("\r", "\n")
