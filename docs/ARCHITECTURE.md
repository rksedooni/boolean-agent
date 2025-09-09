# Boolean Agent — Architecture & Implementation Spec

## 1) Goal

A minimal “agent-shaped” service that accepts either **free‑form recruiter text** or an **existing Boolean query**, then:

* Detects the input type.
* **Free‑form → Boolean**: normalizes via LLM, then lints, repairs, and validates.
* **Boolean → Lint**: lints, performs safe repairs (quotes/parentheses), validates.
* If validation fails, runs deterministic fixes, then an LLM repair‑only step; stops at first validator pass.

---

## 2) High‑Level Architecture (ASCII)

```
+-------------------+            +-------------------+
|   Web UI (HTML)   |  POST /v1/agent  |   FastAPI (app.py) |
|  index.html       | ───────────────▶ |  Controller (Agent)|
+-------------------+                  +---------┬---------+
                                                | Detects looks_like_boolean?
                                                v
                                      +---------------------+
                                      |  Path A (Free‑form) |
                                      |  freeform_to_boolean|
                                      +----------+----------+
                                                 | (Boolean)
                                                 v
+-----------+   +-----------+   +-----------+   +-----------+
| SpellFix  |→→ |  Linter   |→→ | Validator |   |  Success  |
|(optional) |   |(+repair)  |   | (Lark)    |   |  (return) |
+-----------+   +-----------+   +-----------+   +-----------+
                                                 ^     |
                                                 |     v
                                      +----------+-----+----------+
                                      |  Deterministic Hard Fix   |
                                      +---------------------------+
                                                 ^     |
                                                 |     v
                                      +----------+-----+----------+
                                      |    LLM Repair‑Only        |
                                      +---------------------------+

Path B (Boolean) reuses:  SpellFix → Linter(+repair) → Validator → Fixers
```

---

## 3) Components & Responsibilities

* **UI (`index.html`)**: Simple playground that sends POST to `/v1/agent`, shows mode, Boolean, confidence, issues, and raw JSON.
* **Controller (`app.py`)**: Orchestrates agent loop. Detects mode, runs lint/validate/fix steps, aggregates issues, returns after first valid pass.
* **Detector (`detector.py`)**: Heuristics to decide if text already looks like a Boolean (isolated AND/OR/NOT, parentheses, excluding quoted content).
* **LLM Normalizer (`normalizer_llm.py`)**:

  * `freeform_to_boolean(text)`: Prompts model to produce a Boolean (no invention, only obvious typo corrections). Uses tool/function output with JSON fields.
  * `repair_boolean_llm(boolean_text)`: Prompt restricted to structural repair + typo fixes; strictly no term addition/removal.
* **Linter (`linter.py`)**: Intent‑preserving formatting + **minimal auto‑repairs** (balanced quotes/parentheses). Uppercases operators; standardizes spacing; removes redundant outer parens when safe.
* **Validator (`validator.py`)**: Deterministic grammar check via Lark (terms, quoted phrases, NOT precedence, AND/OR); returns parse errors with context.
* **Deterministic Hard Fixer (`fixer.py`)**: Conservative clean‑ups after linting (remove empty parens, dangling operators at ends, duplicate operators, lonely operator groups).
* **(Optional) SpellFixer (`spellfixer.py`)**: Domain lexicon + fuzzy match; fixes obvious token‑level misspellings (skips operators & quoted phrases by default). Can be enabled later.

---

## 4) Agent Loop (Controller Logic)

1. **Detect**

   * `mode = boolean_lint` if `looks_like_boolean(text)` else `freeform_to_boolean`.
2. **Source**

   * Free‑form: `freeform_to_boolean()` → accumulate `issues`, keep `confidence`.
   * Boolean: `cur = text`.
3. **(Optional) SpellFix**

   * Apply `spellfix_boolean(cur)`; append issues.
4. **Lint (+auto‑repair)**

   * `lint_boolean(cur, auto_repair=True)` → standardize case/spacing; balance quotes/parentheses.
   * Validate via Lark; **return if success**.
5. **Deterministic Hard Fix**

   * `repair_harder()` (remove empty parens, dangling ops, etc.) → lint again → validate; **return if success**.
6. **LLM Repair‑Only**

   * `repair_boolean_llm()` (no term invention) → lint again → validate; **return if success**.
7. **Fallback**

   * Return best effort + full `issues` trail.

---

## 5) API Contract

**POST** `/v1/agent`

```json
{
  "text": "free form or boolean"
}
```

**200 OK**

```json
{
  "mode": "freeform_to_boolean | boolean_lint",
  "boolean_query": "(final boolean)",
  "issues": ["...trace of fixes and warnings..."],
  "confidence": 0.74
}
```

**4xx**: Validation/empty input

---

## 6) Prompt Policy (LLM)

* **Allowed**: minimal typo correction, quoting phrases, parentheses to make precedence explicit; spacing/case normalization.
* **Forbidden**: inventing skills/brands/tools; synonym expansion; acronym expansion; term removal; re‑ordering that changes meaning.
* **Output**: Function/tool call with JSON schema; log any corrections under `issues` (e.g., `"typo: 'javva' → 'java'"`).

---

## 7) Project Structure & Where Files Go

```
boolean-agent/
  app.py                       # FastAPI controller with agent loop
  detector.py                  # Boolean-vs-freeform detection
  fixer.py                     # Deterministic hard fixes
  linter.py                    # Lint + minimal repairs (quotes/parens, case/spacing)
  normalizer_llm.py            # LLM prompts: freeform_to_boolean + repair_boolean_llm
  schema.py                    # Pydantic models (AgentInput/AgentOutput/NormalizedBoolean)
  validator.py                 # Lark grammar + validator
  index.html                   # UI playground (local)
  .env                         # OPENAI_API_KEY
  requirements.txt             # Pin runtime deps
  docs/
    ARCHITECTURE.md            # This spec (copy from canvas)
    diagrams/
      boolean-agent-arch.txt   # ASCII diagram (optional)
      boolean-agent-arch.mmd   # Mermaid (optional)
      boolean-agent-arch.svg   # Exported image (optional)
  tests/
    requests.http              # Manual HTTP requests
    unit/
      test_detector.py         # Detector heuristics
      test_linter.py           # Linter + repairs
      test_validator.py        # Grammar acceptance
      test_fixer.py            # Hard-fix behaviors
```

**Where to put this document**: `docs/ARCHITECTURE.md`
**Where to keep diagrams**: `docs/diagrams/` (Mermaid/ASCII/SVG)

---

## 8) Lark Grammar (Validator) — Scope

* Accepts: `PHRASE` (`"..."`), `TERM` (`[A-Za-z0-9._\/+:\-]+`), parentheses, `NOT` > `AND` > `OR` precedence.
* Extend to support: field scoping (e.g., `skills:(java OR ".net")`), proximity operators, fuzzy operators, etc.

---

## 9) Testing Strategy

* **Deterministic suites**: unit tests per component with edge cases (odd quotes, extra parens, dangling ops, duplicated ops, operator spacing).
* **Golden free‑form → Boolean**: JSONL with input and expected output; score exact operators/paren structure and token set.
* **Adversarial**: ambiguous natural text that contains words like *and/or/not* inside quotes and phrases.
* **Performance**: microbenchmarks for linter/validator (ms‑level), optional spellfixer dictionary size.

---

## 10) Observability & Logging

* Log: `mode`, incremental issues, validation errors, and final status (without PII).
* Add correlation‑ID per request.
* Optional: expose `/metrics` (Prometheus) with counts of each path/step taken.

---

## 11) Security & Ops

* Keep `OPENAI_API_KEY` server‑side only; never in UI.
* CORS: restrict to your UI origin in prod.
* Rate‑limit `/v1/agent` to prevent abuse.
* Timeouts & retries on upstream LLM calls; circuit breaker if needed.
* If exposing outside VPN, put behind auth (basic/Bearer/JWT) and TLS.

---

## 12) Roadmap (optional)

* Field scoping & ES‑aware canonicalization (e.g., `skills:(...)`, `title:(...)`).
* Zero‑result guard: call ES `/_count` and warn if 0.
* Synonym dictionary phase (explicit, opt‑in transform; still validated and linted).
* Telemetry‑guided prompt tuning and regression alarms.
