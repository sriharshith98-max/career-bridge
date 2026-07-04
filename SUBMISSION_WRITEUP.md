# CareerBridge — Submission Writeup

## Project Overview

**CareerBridge** is an AI-powered career coaching agent built on Google's Agent Development Kit (ADK) 2.0. It targets first-time and entry-level job seekers who need help polishing their resumes, discovering relevant positions, and practicing for interviews — all through a single conversational interface.

The system demonstrates the following ADK capabilities:

- **Multi-Agent Architecture** — An orchestrator delegates tasks to specialized sub-agents (Resume Reviewer + Mock Interviewer)
- **ADK 2.0 Workflow Graph API** — A declarative graph of function nodes with conditional routing and looping
- **MCP Server Integration** — An MCP server exposing 3 tools (`search_jobs`, `suggest_resume_templates`, `log_interview_feedback`) over stdio transport
- **Security Checkpoint** — A dedicated workflow node that scrubs PII, detects prompt injection, and enforces domain relevancy — with structured JSON audit logging
- **Human-in-the-Loop (HITL)** — `RequestInput` nodes collect user responses mid-workflow for interview answers and consent prompts

---

## Agent Architecture

### Workflow Graph

The workflow follows a linear-then-branching pattern:

1. **START → `security_checkpoint`**: Every message is screened for injection, PII, and relevancy.
2. **`security_checkpoint` → (SAFE | SECURITY_EVENT)**: Clean messages route to the orchestrator; flagged messages route to the security event handler.
3. **`orchestrator_node` → (resume_review | mock_interview | end)**: The orchestrator uses keyword-based intent parsing to route.
4. **`resume_review_node` → `prompt_for_interview_node`**: After resume feedback, the user is asked if they want a mock interview.
5. **`mock_interviewer_node` ↔ `get_user_answer_node`**: A looping HITL pattern that runs for N turns (default 3), then scores.

### Sub-Agents

| Agent | Model | Tools |
|---|---|---|
| `resume_reviewer_agent` | Gemini 2.5 Flash | `search_jobs`, `suggest_resume_templates` (via MCP) |
| `mock_interviewer_agent` | Gemini 2.5 Flash | `log_interview_feedback` (via MCP) |
| `orchestrator_agent` | Gemini 2.5 Flash | `AgentTool(resume_reviewer)`, `AgentTool(mock_interviewer)` |

### State Management

Shared workflow state (`CareerBridgeState`) tracks:
- User request and resume text
- Resume feedback from the reviewer
- Interview history (question/answer pairs), current turn, max turns
- Completion flag and audit log

---

## MCP Server

The MCP server (`app/mcp_server.py`) runs as a subprocess using stdio transport and exposes:

1. **`search_jobs(query, location)`** — Searches a mock database of entry-level positions with keyword + location filtering
2. **`suggest_resume_templates(industry)`** — Returns industry-specific resume structure recommendations (Tech, Healthcare, General)
3. **`log_interview_feedback(candidate_name, score, feedback_text)`** — Logs the mock interview evaluation record

---

## Security Implementation

The `security_checkpoint` function node runs as the first step in every conversation turn:

### PII Redaction (5 categories)
- Email addresses → `[EMAIL_REDACTED]`
- Phone numbers → `[PHONE_REDACTED]`
- Social Security Numbers → `[SSN_REDACTED]`
- Credit card numbers → `[CREDIT_CARD_REDACTED]`
- Street addresses → `[ADDRESS_REDACTED]`

### Prompt Injection Detection
Checks for 7 known injection patterns including "ignore previous instructions", "system prompt", "override instructions", "bypass security", etc.

### Domain Filtering
Verifies the request contains career-related keywords before allowing it through.

### Audit Logging
Every request generates a structured JSON audit entry written to:
- In-memory workflow state (`ctx.state["audit_log"]`)
- On-disk file (`audit.log`) for post-run analysis

Example audit entry:
```json
{
  "timestamp": "2026-07-03T06:00:00Z",
  "input_length": 45,
  "injection_detected": false,
  "pii_scrubbed": true,
  "pii_types": ["EMAIL"],
  "career_related": true,
  "decision": "PASSED",
  "severity": "INFO"
}
```

---

## Technical Stack

| Component | Technology |
|---|---|
| Framework | Google ADK 2.0 |
| Model | Gemini 2.5 Flash |
| Language | Python 3.11+ |
| MCP SDK | mcp 1.x (FastMCP, stdio transport) |
| Package Manager | uv |
| Scaffolding | agents-cli 0.5.0 |
| Deployment Target | Agent Runtime |

---

## How to Run

```bash
# Install deps
uv sync --all-groups

# Set your API key
echo "GOOGLE_API_KEY=your-key-here" > .env

# Launch playground
uv run adk web --port 18081 app
```

---

## Challenges & Learnings

1. **ADK 2.0 Workflow API is new** — Documentation is still evolving. Reverse-engineering the `Workflow`, `Context`, and `RequestInput` interfaces required inspecting source code.
2. **MCP stdio transport** — Ensuring the MCP server subprocess starts correctly from the agent process required careful path resolution with `os.path.dirname(__file__)`.
3. **HITL Looping** — The mock interview loop (`mock_interviewer_node ↔ get_user_answer_node`) required careful state management to avoid infinite loops while supporting N configurable turns.
4. **Security as a Workflow Node** — Implementing security as a first-class workflow node (rather than middleware) gives it full access to the workflow context and routing, allowing it to block requests before any LLM call.
