# app.py
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from schema import AgentInput, AgentOutput
from detector import looks_like_boolean
from normalizer_llm import freeform_to_boolean, repair_boolean_llm
from linter import lint_boolean
from fixer import repair_harder
from validator import validate_boolean_syntax

# Load .env (OPENAI_API_KEY etc.)
load_dotenv()

app = FastAPI(
    title="Boolean Agent",
    version="1.0.0",
    description="Detects free-form vs boolean; normalizes/lints; validates; retries with safe deterministic + LLM repair."
)

# CORS for local UI (tighten in prod)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # e.g., ["http://127.0.0.1:5173"] in prod
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/healthz")
def healthz():
    # Minimal health readout; extend as needed
    return {"ok": True, "env_has_key": bool(os.getenv("OPENAI_API_KEY"))}

@app.post("/v1/agent", response_model=AgentOutput)
def agent(input: AgentInput):
    """
    Minimal 'agent' controller:
    - Detects boolean vs free-form
    - Free-form path: LLM normalize -> lint(+repair) -> validate
    - Boolean path: lint(+repair) -> validate
    - If validation fails: deterministic hard-fix -> validate
    - If still failing: LLM repair-only -> lint(+repair) -> validate
    - Returns best valid result (or best effort with issues)
    """
    text = input.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty input.")

    issues_all = []
    mode = "boolean_lint" if looks_like_boolean(text) else "freeform_to_boolean"

    # STEP 0 — source
    if mode == "freeform_to_boolean":
        nb = freeform_to_boolean(text)
        cur = nb.boolean_query
        conf = nb.confidence
        if nb.issues:
            issues_all += nb.issues
    else:
        cur = text
        conf = None

    # STEP 1 — lint (+minimal repairs)
    cur, lint_issues = lint_boolean(cur, auto_repair=True)
    if lint_issues:
        issues_all += lint_issues

    errors = validate_boolean_syntax(cur)
    if not errors:
        return AgentOutput(mode=mode, boolean_query=cur, issues=issues_all, confidence=conf)
    issues_all += [f"Validator errors after lint: {e}" for e in errors]

    # STEP 2 — deterministic hard fixer (intent-preserving deletions/cleanup)
    cur2, hard_issues = repair_harder(cur)
    if hard_issues:
        issues_all += hard_issues
    # normalize again after hard fix
    cur2, lint_issues2 = lint_boolean(cur2, auto_repair=True)
    if lint_issues2:
        issues_all += lint_issues2

    errors = validate_boolean_syntax(cur2)
    if not errors:
        return AgentOutput(mode=mode, boolean_query=cur2, issues=issues_all, confidence=conf)
    issues_all += [f"Validator errors after hard fix: {e}" for e in errors]

    # STEP 3 — LLM repair-only (no term invention/removal)
    cur3, rep_issues = repair_boolean_llm(cur2)
    if rep_issues:
        issues_all += rep_issues
    # Final lint for case/spacing + minimal balancing
    cur3, lint_issues3 = lint_boolean(cur3, auto_repair=True)
    if lint_issues3:
        issues_all += lint_issues3

    errors = validate_boolean_syntax(cur3)
    if not errors:
        return AgentOutput(mode=mode, boolean_query=cur3, issues=issues_all, confidence=conf)
    issues_all += [f"Validator errors after LLM repair: {e}" for e in errors]

    # Fallback: give best effort (last attempt), with all issues surfaced
    return AgentOutput(mode=mode, boolean_query=cur3, issues=issues_all, confidence=conf)
