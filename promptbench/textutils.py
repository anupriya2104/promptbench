"""Small text helpers used by evaluators and the mock provider."""

from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from typing import Any

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)

ABSTAIN_RE = re.compile(
    r"(i\s*(do\s*not|don'?t)\s*know"
    r"|(is|are|was|were|isn'?t|aren'?t)?\s*not\s+(mentioned|stated|provided|specified|given|included|available)"
    r"|(does|do|did)\s*(not|n'?t)\s+(say|mention|state|specify|include|provide|contain|indicate|give)"
    r"|no\s+mention|there\s+is\s+no\s+(information|mention|data|detail)|no\s+information"
    r"|cannot\s+(be\s+)?(determined|answer(ed)?)|can'?t\s+(be\s+)?(determined|answer(ed)?)"
    r"|not\s+in\s+the\s+(context|passage|text)|unanswerable|insufficient\s+information)",
    re.IGNORECASE,
)


def normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s%.-]", " ", text)
    return re.sub(r"\s+", " ", text).strip(" .")


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize(a), normalize(b)).ratio()


def is_abstention(text: str) -> bool:
    return bool(ABSTAIN_RE.search(text))


def extract_json(text: str, strict: bool = False) -> tuple[Any | None, str | None]:
    """Parse JSON from a model response.

    strict=True  -> the whole response must be valid JSON.
    strict=False -> also accept JSON inside markdown fences or embedded in prose.
    Returns (obj, error_message).
    """
    candidate = text.strip()
    try:
        return json.loads(candidate), None
    except json.JSONDecodeError as exc:
        first_error = f"invalid JSON: {exc.msg} (line {exc.lineno}, col {exc.colno})"
    if strict:
        return None, first_error

    fence = _FENCE_RE.search(candidate)
    if fence:
        try:
            return json.loads(fence.group(1).strip()), None
        except json.JSONDecodeError:
            pass

    for opener, closer in (("{", "}"), ("[", "]")):
        start, end = candidate.find(opener), candidate.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(candidate[start : end + 1]), None
            except json.JSONDecodeError:
                continue
    return None, first_error


def get_path(obj: Any, path: str) -> Any:
    """Read a dotted path such as ``answer.label`` or ``items.0`` from parsed JSON."""
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict):
            if part not in cur:
                raise KeyError(path)
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit():
            cur = cur[int(part)]
        else:
            raise KeyError(path)
    return cur


NUMBER_RE = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?%?")
PROPER_NOUN_RE = re.compile(r"\b[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*\b")

_STOP_CAPS = {
    "The", "A", "An", "It", "This", "That", "These", "Those", "Based", "According",
    "Yes", "No", "I", "In", "On", "At", "For", "From", "However", "Sure", "Here",
    "Approximately", "About", "Answer", "Context", "As", "Its", "They", "There",
}


def extract_claims(text: str) -> list[str]:
    """Pull out checkable 'facts' from a response: numbers and proper nouns."""
    claims = [m.group(0).replace(",", "").rstrip("%") for m in NUMBER_RE.finditer(text)]
    for m in PROPER_NOUN_RE.finditer(text):
        words = [w for w in m.group(0).split() if w not in _STOP_CAPS]
        if words:
            claims.append(" ".join(words))
    # de-duplicate, keep order
    seen: set[str] = set()
    out = []
    for c in claims:
        if c and c.lower() not in seen:
            seen.add(c.lower())
            out.append(c)
    return out


def claim_supported(claim: str, source: str) -> bool:
    src = source.replace(",", "").lower()
    claim_l = claim.lower()
    if claim_l in src:
        return True
    # multi-word proper nouns: accept if every word appears in the source
    words = claim_l.split()
    return len(words) > 1 and all(w in src for w in words)
