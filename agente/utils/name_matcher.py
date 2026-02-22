"""Fuzzy name matching ported from Van List 2026 _fuzzy_match_driver."""

from __future__ import annotations

from typing import Optional


def fuzzy_match_name(file_name: str, known_names: list[str]) -> Optional[str]:
    """Match an informal/short name against a list of known canonical names.

    Strategy (in order):
    1. Exact match (case-insensitive)
    2. Last name exact + first name prefix (e.g. "Ben Angilley" -> "Benjamin Angilley")
    3. All input tokens found as prefixes of some known-name token
       (e.g. "Simon Abbott" -> "Simon Peter Abbott")

    Returns the matched canonical name or None.
    """
    normalized = file_name.strip().lower()
    file_tokens = normalized.split()
    if not file_tokens:
        return None

    # 1. Exact match
    for name in known_names:
        if name.strip().lower() == normalized:
            return name

    # 2. Last name exact + first name prefix
    file_last = file_tokens[-1]
    file_first = file_tokens[0]
    candidates: list[str] = []
    for name in known_names:
        db_tokens = name.strip().lower().split()
        if not db_tokens:
            continue
        db_last = db_tokens[-1]
        db_first = db_tokens[0]
        if db_last != file_last:
            continue
        if db_first == file_first or db_first.startswith(file_first) or file_first.startswith(db_first):
            candidates.append(name)

    if len(candidates) == 1:
        return candidates[0]

    # 3. Token-based: all file tokens appear as prefixes of some DB token
    for name in known_names:
        db_tokens = name.strip().lower().split()
        matched_all = True
        for ft in file_tokens:
            if not any(dt.startswith(ft) or ft.startswith(dt) for dt in db_tokens):
                matched_all = False
                break
        if matched_all:
            return name

    return None


def normalize_registration(reg: str) -> str:
    """Normalise a vehicle registration to uppercase with no spaces."""
    return reg.strip().upper().replace(" ", "")
