import re

_OP = r"(AND|OR|NOT)"
# Unquoted operator detection: operator bounded by non-word or parentheses
_OP_ISOLATED = re.compile(rf'(?<![A-Za-z0-9_"])({_OP})(?![A-Za-z0-9_"])')

def _strip_quoted(s: str) -> str:
    # remove text inside double quotes for operator scanning
    return re.sub(r'"[^"]*"', '"__PHRASE__"', s)

def looks_like_boolean(q: str) -> bool:
    s = q.strip()
    if not s:
        return False
    # If there are parentheses, that’s a strong signal (but still check operators)
    has_paren = "(" in s or ")" in s

    # Replace quoted spans to avoid false positives inside quotes
    unquoted = _strip_quoted(s)

    # Count isolated uppercase operators
    ops = re.findall(_OP_ISOLATED, unquoted)
    op_count = len(ops)

    # Strong signal if >=1 operator AND (has parentheses OR multiple operators)
    if op_count >= 1 and (has_paren or op_count >= 2):
        return True

    # Also allow patterns like: "java AND spring" (no paren but clear uppercase op)
    if op_count >= 1 and re.search(r"\b\w+\s+(AND|OR|NOT)\s+\w+\b", unquoted):
        return True

    return False
