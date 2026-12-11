"""Data guard: keeps secrets and personal data out of shared agent memory.

Shared memory is read by every agent, and in live mode it is sent to an LLM.
Anything written to it should be safe to share. Before text reaches the
graph, AgentOS scans it and, depending on AGENTOS_GUARD:

  redact (default)  replace each finding with [REDACTED:<kind>] and keep the memory
  block             refuse the write
  off               store as is

Also enforces input limits so a misbehaving agent can't bloat the store.
"""

from __future__ import annotations

import os
import re

MAX_TEXT = 2000
MAX_QUERY = 500
MAX_ENTITIES = 12
MAX_ENTITY_LEN = 60
MAX_EVIDENCE = 20
MAX_K = 25
MAX_CYPHER = 2000
AGENT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.\-]{0,39}$")


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


# (kind, pattern, optional validator). Order matters: specific before generic.
_RULES: list[tuple[str, re.Pattern, object]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"), None),
    ("api_key", re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{16,}\b"), None),
    ("api_key", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b"), None),
    ("api_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), None),
    ("api_key", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}\b"), None),
    ("api_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), None),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"), None),
    ("bearer_token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{16,}"), None),
    ("credential", re.compile(r"(?i)\b(password|passwd|pwd|passphrase|secret|api[_\- ]?key|access[_\- ]?token|token)\b(\s*(?:is|=|:)\s*)([^\s,;]{6,})"), None),
    ("email", re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), None),
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b"), None),
    ("card_number", re.compile(r"\b\d(?:[ \-]?\d){12,18}\b"), lambda m: _luhn(re.sub(r"\D", "", m))),
    ("phone", re.compile(r"(?<![\w.])\+?\d{1,3}[ \-.]?\(?\d{2,4}\)?(?:[ \-.]?\d{3,4}){2,3}(?![\w.])"), None),
]


def mode() -> str:
    m = os.environ.get("AGENTOS_GUARD", "redact").strip().lower()
    return m if m in ("redact", "block", "off") else "redact"


def scan(text: str) -> tuple[str, list[str]]:
    """Return (redacted_text, kinds_found)."""
    if not text:
        return text, []
    found: list[str] = []
    out = text
    for kind, rx, check in _RULES:
        def sub(m, kind=kind, check=check):
            if check and not check(m.group(0)):
                return m.group(0)
            found.append(kind)
            if kind == "credential":
                return f"{m.group(1)}{m.group(2)}[REDACTED:secret]"
            return f"[REDACTED:{kind}]"
        out = rx.sub(sub, out)
    return out, found


class GuardError(ValueError):
    pass


def clean(text: str, field: str = "text", limit: int = MAX_TEXT) -> tuple[str, list[str]]:
    if text is None:
        return text, []
    text = str(text)
    if len(text) > limit:
        raise GuardError(f"{field} is {len(text)} characters; the limit is {limit}")
    m = mode()
    if m == "off":
        return text, []
    red, kinds = scan(text)
    if kinds and m == "block":
        raise GuardError(f"{field} contains {', '.join(sorted(set(kinds)))}; AGENTOS_GUARD=block refuses it")
    return red, kinds


def check_agent(name: str) -> str:
    name = str(name or "").strip()
    if not AGENT_NAME.match(name):
        raise GuardError("agent name must be 1-40 letters, digits, spaces, '.', '_' or '-'")
    return name
