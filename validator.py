from lark import Lark, UnexpectedInput

_BOOLEAN_GRAMMAR = r"""
?start: expr

?expr: or_expr
?or_expr: and_expr (OR and_expr)*
?and_expr: not_expr (AND not_expr)*
?not_expr: (NOT not_expr) | atom
?atom: PHRASE
     | TERM
     | "(" expr ")"

PHRASE: ESCAPED_STRING
TERM: /[A-Za-z0-9._\/+:\-]+/

%import common.ESCAPED_STRING
%import common.WS
%ignore WS

AND: "AND"
OR: "OR"
NOT: "NOT"
"""

_parser = Lark(_BOOLEAN_GRAMMAR, start="start", parser="lalr")

def validate_boolean_syntax(q: str) -> list[str]:
    try:
        _parser.parse(q)
        return []
    except UnexpectedInput as e:
        return [f"Syntax error near: '{e.get_context(q)}'"]
