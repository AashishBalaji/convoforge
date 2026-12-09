"""Entity extraction.

Pattern-based rather than a statistical NER model, matching how a
builder would actually define entities on a platform like this: a
business user types a regex (or picks from a handful of built-in
patterns) for "order ID looks like ORD-12345", not a technical user
training an NER model per entity. Built-in patterns cover the common
cases; custom entities register as a dict of name -> compiled pattern.
"""
from __future__ import annotations

import re
from typing import Dict, Optional

BUILTIN_PATTERNS: Dict[str, str] = {
    "email": r"[\w\.\-]+@[\w\-]+\.[\w\.\-]+",
    "phone_number": r"(?:\+?\d{1,3}[-\s]?)?\d{10}",
    "order_id": r"\bORD-\d{3,10}\b",
    "request_id": r"\bREQ-\d{1,10}\b",
    "date": r"\b\d{4}-\d{2}-\d{2}\b",
    # Negative lookbehind excludes digits glued to a hyphenated code like
    # ORD-12345 or REQ-42, which would otherwise also match as a bare number.
    "number": r"(?<!-)\b\d+(?:\.\d+)?\b",
}


class EntityExtractor:
    def __init__(self):
        self._patterns: Dict[str, re.Pattern] = {
            name: re.compile(pattern, re.IGNORECASE) for name, pattern in BUILTIN_PATTERNS.items()
        }

    def register(self, name: str, pattern: str) -> None:
        self._patterns[name] = re.compile(pattern, re.IGNORECASE)

    def extract_all(self, text: str) -> Dict[str, str]:
        found = {}
        for name, pattern in self._patterns.items():
            match = pattern.search(text)
            if match:
                found[name] = match.group(0)
        return found

    def extract_one(self, text: str, entity_name: str) -> Optional[str]:
        pattern = self._patterns.get(entity_name)
        if not pattern:
            return None
        match = pattern.search(text)
        return match.group(0) if match else None
