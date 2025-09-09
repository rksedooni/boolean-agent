# fixer.py
import re
from typing import List, Tuple

_OP = r"(AND|OR|NOT)"
_OP_B = re.compile(rf"\b{_OP}\b")

def _collapse_spaces(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return s

def remove_empty_parens(q: str) -> Tuple[str, List[str]]:
    issues = []
    q2 = re.sub(r"\(\s*\)", "", q)
    if q2 != q:
        issues.append("Removed empty parentheses.")
    return q2, issues

def remove_dangling_ops(q: str) -> Tuple[str, List[str]]:
    issues = []
    q2 = q

    # Remove operator at start (except leading NOT is allowed)
    q3 = re.sub(r"^\s*(AND|OR)\b\s*", "", q2, flags=re.IGNORECASE)
    if q3 != q2:
        issues.append("Removed leading dangling operator.")
        q2 = q3

    # Remove operator at end
    q3 = re.sub(r"\b(AND|OR|NOT)\s*$", "", q2, flags=re.IGNORECASE)
    if q3 != q2:
        issues.append("Removed trailing dangling operator.")
        q2 = q3

    # Remove repeated operators (e.g., AND AND)
    def _dedup_ops(m):
        # keep the first, drop subsequent
        return f" {m.group(1)} "

    q3 = re.sub(rf"\s+({_OP})\s+\1\b", _dedup_ops, q2, flags=re.IGNORECASE)
    if q3 != q2:
        issues.append("Collapsed duplicated operators.")
        q2 = q3

    return _collapse_spaces(q2), issues

def remove_lonely_binary_ops_between_parens(q: str) -> Tuple[str, List[str]]:
    """
    Fix patterns like: '(java AND )' or '( AND java )' → drop the lonely operator.
    We prefer deletion over guessing missing term.
    """
    issues = []
    q2 = re.sub(r"\(\s*(AND|OR)\s*\)", "()", q, flags=re.IGNORECASE)
    if q2 != q:
        issues.append("Removed lonely binary operator inside parentheses.")
    return _collapse_spaces(q2), issues

def repair_harder(q: str) -> Tuple[str, List[str]]:
    issues: List[str] = []
    cur = q

    cur, is1 = remove_empty_parens(cur); issues += is1
    cur, is2 = remove_dangling_ops(cur); issues += is2
    cur, is3 = remove_lonely_binary_ops_between_parens(cur); issues += is3

    # After deletions, collapse multiple parens gaps: ') (' → ') OR (' is tempting but changes logic.
    # We will just space-normalize; validator will still catch if an operator is needed.
    cur = _collapse_spaces(cur)

    return cur, issues
