# linter.py
import re
from typing import List, Tuple

_OPS = ["AND", "OR", "NOT"]

def _upper_ops(s: str) -> str:
    # replace case-insensitively when operator is isolated
    for op in _OPS:
        s = re.sub(rf"\b{op}\b", op, s, flags=re.IGNORECASE)
    return s

def _normalize_spaces(s: str) -> str:
    # space around parens
    s = re.sub(r"\(", " ( ", s)
    s = re.sub(r"\)", " ) ", s)
    # collapse spaces
    s = re.sub(r"\s+", " ", s).strip()
    # ensure spaces around operators
    s = re.sub(r"\s*(AND|OR|NOT)\s*", r" \1 ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def _balanced_parens(s: str) -> bool:
    bal = 0
    for ch in s:
        if ch == "(":
            bal += 1
        elif ch == ")":
            bal -= 1
            if bal < 0:
                return False
    return bal == 0

def _count_unquoted_quotes(s: str) -> int:
    # Count double quotes not escaped. We treat \" as literal.
    cnt = 0
    i = 0
    while i < len(s):
        if s[i] == "\\":
            i += 2
            continue
        if s[i] == '"':
            cnt += 1
        i += 1
    return cnt

def repair_quotes(q: str) -> Tuple[str, List[str]]:
    """
    Deterministic, minimal repair:
    - If there is exactly one stray quote -> remove it.
    - If odd number of quotes (>1), and the last quote opens a phrase -> add a closing quote at end of that token/group.
    - We never insert interior quotes except at the end of line if clearly needed.
    """
    issues: List[str] = []
    quote_count = _count_unquoted_quotes(q)

    if quote_count % 2 == 0:
        return q, issues  # already balanced

    # Odd count -> try minimal repair
    # Heuristic 1: if there's exactly 1 quote, it's stray -> remove it
    if quote_count == 1:
        q2 = q.replace('"', "", 1)
        issues.append("Removed stray quote to balance quotes.")
        return q2, issues

    # Heuristic 2: If the string ends inside a quote, close it at the end
    # Find the last unescaped quote position
    last = None
    i = 0
    while i < len(q):
        if q[i] == "\\":
            i += 2
            continue
        if q[i] == '"':
            last = i
        i += 1

    if last is not None and q.count('"', last+1) % 2 == 0:
        # Last quote is opening; append a closing quote at end of the current token
        # We'll close at the very end as a conservative fix
        q2 = q + '"'
        issues.append("Appended closing quote at end to balance quotes.")
        return q2, issues

    # Fallback: remove the last quote if still odd
    q2 = q[:last] + q[last+1:] if last is not None else q
    if q2 != q:
        issues.append("Removed an extra quote to balance quotes.")
    return q2, issues

def repair_parens(q: str) -> Tuple[str, List[str]]:
    """
    Deterministic, minimal repair for parentheses:
    - If there are more closing than opening -> delete extra right parens from right to left.
    - If more opening than closing -> append required number of ')' at the end.
    We do NOT reorder tokens or move parens across operators.
    """
    issues: List[str] = []

    opens = q.count("(")
    closes = q.count(")")
    if opens == closes:
        return q, issues

    q2 = q
    if closes > opens:
        # Remove surplus right-parens from the right, minimally
        to_remove = closes - opens
        s = list(q2)
        for i in range(len(s)-1, -1, -1):
            if to_remove == 0: break
            if s[i] == ")":
                s[i] = ""  # remove it
                to_remove -= 1
        q2 = "".join(s)
        issues.append("Removed surplus closing parenthesis to balance parentheses.")
    elif opens > closes:
        # Append exactly the number of missing ')'
        q2 = q2 + (")" * (opens - closes))
        issues.append("Appended missing closing parenthesis at end to balance parentheses.")

    return q2, issues

def lint_boolean(q: str, *, auto_repair: bool = True) -> Tuple[str, List[str]]:
    """
    Intent-preserving lint:
    1) Normalize operator case & spacing
    2) Optionally repair unbalanced quotes/parentheses
    3) Remove redundant outer parentheses (safe only)
    """
    issues: List[str] = []
    original = q

    # Step 0: quick report before changes
    if _count_unquoted_quotes(q) % 2 != 0:
        issues.append("Unbalanced quotes detected.")
    if not _balanced_parens(q):
        issues.append("Unbalanced parentheses detected.")

    # Step 1: normalize ops & spacing early so repairs have clean text
    q2 = _upper_ops(q)
    q2 = _normalize_spaces(q2)

    # Step 2: auto-repair (strictly minimal)
    if auto_repair:
        q3, q_issues = repair_quotes(q2)
        issues.extend(q_issues)
        q2 = _normalize_spaces(q3)

        q3, p_issues = repair_parens(q2)
        issues.extend(p_issues)
        q2 = _normalize_spaces(q3)

    # Step 3: remove redundant full-wrap parentheses if safe
    def _balanced(s: str) -> bool:
        bal = 0
        for ch in s:
            if ch == "(": bal += 1
            elif ch == ")":
                bal -= 1
                if bal < 0: return False
        return bal == 0

    if _balanced(q2) and q2.startswith("(") and q2.endswith(")"):
        inner = q2[1:-1].strip()
        if _balanced(inner):
            q2 = inner
            issues.append("Removed redundant outer parentheses.")

    # Note about normalization
    if q2 != original:
        issues.append("Standardized operator case and spacing.")

    return q2, issues
