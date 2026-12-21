from __future__ import annotations


def normalize_hotkey_combination(combination: str) -> str:
    normalized = combination.strip().replace("<option>", "<alt>")
    normalized = normalized.replace("+space", "+<space>")
    normalized = normalized.replace("<space>>", "<space>")
    return normalized


def display_hotkey(combination: str) -> str:
    return combination.replace("<", "").replace(">", "").replace("+", " + ").title()
