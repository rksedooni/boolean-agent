# Boolean Agent

> A minimal “agent-shaped” service that accepts either free-form recruiter text or an existing Boolean query, then normalizes it into a valid Boolean search string.

---

## ✨ Overview

This project demonstrates an **LLM-assisted Boolean query agent**:

- Detects input type:
  - **Free-form text** → converts to Boolean query via LLM.
  - **Existing Boolean query** → lints and repairs.
- Applies:
  - **Linting & minimal repairs** (quotes, parentheses, operator case/spacing).
  - **Deterministic hard fixes** (dangling operators, empty parens).
  - **LLM repair-only** as a last resort (no term invention).
- Validates syntax with a **Lark grammar**.
- Returns JSON response with:
  - Mode (`freeform_to_boolean` / `boolean_lint`).
  - Final Boolean query.
  - Issues & corrections (typos, repairs).
  - Confidence (if free-form → Boolean).

A small **HTML UI** is included (`index.html`) for experimentation.

---

## 🗂 Repo Structure

boolean-agent/
app.py # FastAPI controller (agent loop)
detector.py # Detects Boolean vs free-form
fixer.py # Deterministic hard fixes
linter.py # Linter + minimal repairs
normalizer_llm.py # LLM prompts: freeform_to_boolean + repair_boolean_llm
schema.py # Pydantic models
validator.py # Lark grammar + validator
index.html # Playground UI
requirements.txt # Python deps
.env.example # Copy to .env and set OPENAI_API_KEY
.gitignore
docs/
ARCHITECTURE.md # Architecture & implementation spec
tests/
requests.http # Sample HTTP tests (VS Code REST Client)


---

## 🚀 Getting Started

### 1. Clone the repo

```bash
git clone <REPO_URL> boolean-agent
cd boolean-agent

2. Create virtual environment

Windows (PowerShell):

python -m venv .venv
.venv\Scripts\activate


macOS/Linux (bash/zsh):

python3 -m venv .venv
source .venv/bin/activate

3. Install dependencies
pip install -r requirements.txt

4. Environment variables

Copy .env.example to .env and set your OpenAI API key:

OPENAI_API_KEY=sk-REPLACE_ME

5. Run API server
uvicorn app:app --reload --port 8000


Check health:

http://127.0.0.1:8000/healthz


Should return:

{"ok": true, "env_has_key": true}

6. Run UI

Option A — Double-click index.html in your file explorer.

Option B — Serve with Python:

python -m http.server 5173


Open: http://127.0.0.1:5173/index.html

(make sure API URL is set to http://127.0.0.1:8000/v1/agent)

📡 API Usage
POST /v1/agent

Request:

{ "text": "Need senior Java or .NET with microservices; AWS preferred; exclude fresher" }


Response:

{
  "mode": "freeform_to_boolean",
  "boolean_query": "(\"senior\" AND (java OR \".net\") AND microservices AND aws) NOT fresher",
  "issues": [
    "typo: 'javva' → 'java'",
    "Standardized operator case and spacing"
  ],
  "confidence": 0.82
}

🧪 Testing

REST Client (VS Code): open tests/requests.http and click “Send Request”.

Curl:

curl -X POST http://127.0.0.1:8000/v1/agent \
     -H "Content-Type: application/json" \
     -d '{"text":"java AND sprng"}'

🛠 Development Notes

Prompts: See normalizer_llm.py. Prompts are carefully scoped:

Allowed: typo correction, quote/paren fixes, operator normalization.

Forbidden: inventing/removing terms, synonym expansion, changing intent.

Grammar: See validator.py. Lark grammar ensures syntactic correctness.

Deterministic repairs: linter.py + fixer.py handle safe, rule-based fixes before any LLM fallback.

UI: Minimal HTML/JS, configurable API URL, copy-to-clipboard support.