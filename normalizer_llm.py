import json, os
from typing import Tuple, List
from dotenv import load_dotenv
from openai import OpenAI
from schema import NormalizedBoolean

load_dotenv()
_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

SYSTEM_PROMPT = """You convert recruiter conversational intent into a safe Boolean query.

ALLOWED TRANSFORMS
- Correct only obvious typos (minimal edit distance) in the user's wording.
- Quote phrases the user clearly intends as phrases.
- Make operator precedence explicit with parentheses.
- Normalize operator case to AND/OR/NOT and standardize spacing.

FORBIDDEN TRANSFORMS
- Do NOT invent skills/brands/tools, expand acronyms, or add synonyms.
- Do NOT drop any user-provided keywords/phrases.
- Do NOT change field semantics or reorder logic beyond what is required for valid Boolean grouping.

OUTPUT RULES
- Produce a single-line Boolean string suitable for backend search.
- Prefer the smallest edit that yields valid syntax.
- If something is ambiguous, keep the literal user intent and list concerns in 'issues'.
- When you correct a typo, add a short note in 'issues' as: "typo: '<from>' → '<to>'".
"""

_BOOLEAN_TOOL = [{
    "type": "function",
    "function": {
        "name": "emit_boolean",
        "description": "Return the final normalized Boolean query and notes.",
        "parameters": {
            "type": "object",
            "properties": {
                "boolean_query": {"type": "string"},
                "issues": {"type": "array", "items": {"type": "string"}},
                "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
            },
            "required": ["boolean_query", "confidence"],
            "additionalProperties": False
        }
    }
}]

def freeform_to_boolean(text: str) -> NormalizedBoolean:
    chat = _client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        tools=_BOOLEAN_TOOL,
        tool_choice={"type": "function", "function": {"name": "emit_boolean"}},
        temperature=0
    )
    msg = chat.choices[0].message
    if not msg.tool_calls:
        # fallback: return minimal passthrough
        return NormalizedBoolean(boolean_query=text, issues=["No tool call returned."], confidence=0.5)
    data = json.loads(msg.tool_calls[0].function.arguments)
    return NormalizedBoolean(**data)

# normalizer_llm.py (append this)

_REPAIR_TOOL = [{
    "type": "function",
    "function": {
        "name": "emit_repaired",
        "description": "Return a repaired Boolean query. Do NOT add or remove keywords; only adjust quotes/parentheses/case/spacing.",
        "parameters": {
            "type": "object",
            "properties": {
                "boolean_query": {"type": "string"},
                "issues": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["boolean_query"],
            "additionalProperties": False
        }
    }
}]

REPAIR_SYSTEM = """You repair Boolean queries without changing the user's intent.

ALLOWED
- Correct obvious typos in existing tokens (minimal edit distance).
- Balance/adjust parentheses and quotes.
- Uppercase operators (AND/OR/NOT) and normalize spacing.

FORBIDDEN
- Do NOT add/remove keywords, brands, acronyms, or synonyms.
- Do NOT expand acronyms.
- Do NOT restructure logic beyond what is necessary for valid syntax.

OUTPUT RULES
- Single-line Boolean suitable for backend search.
- Use the smallest edit that yields valid syntax.
- When you correct a typo, add an 'issues' note: "typo: '<from>' → '<to>'".
"""

def repair_boolean_llm(boolean_text: str) -> Tuple[str, List[str]]:
    chat = _client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": REPAIR_SYSTEM},
            {"role": "user", "content": boolean_text},
        ],
        tools=_REPAIR_TOOL,
        tool_choice={"type": "function", "function": {"name": "emit_repaired"}},
        temperature=0
    )
    msg = chat.choices[0].message
    if not msg.tool_calls:
        return boolean_text, ["LLM repair returned no tool call."]
    data = json.loads(msg.tool_calls[0].function.arguments)
    return data.get("boolean_query", boolean_text), data.get("issues", [])
