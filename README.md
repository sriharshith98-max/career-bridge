# 🌉 CareerBridge — AI Career Coach Agent

> **An ADK 2.0 multi-agent system** that reviews resumes, finds entry-level jobs, and conducts interactive mock interviews — with built-in security & PII protection.

---

## ✨ Features

| Capability | Description |
|---|---|
| **Resume Review** | Analyzes structure, clarity, and targeting of your resume against your desired role |
| **Job Search** | Finds matching entry-level positions via the MCP Server tool |
| **Mock Interview** | Multi-turn interactive interview with scoring & feedback |
| **Security Checkpoint** | PII scrubbing (email, phone, SSN, credit card, address), prompt injection detection, domain filtering |
| **Human-in-the-Loop** | Uses `RequestInput` for interactive interview turns and confirmation prompts |
| **Audit Logging** | Structured JSON audit trail written to `audit.log` and persisted in workflow state |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                    ADK 2.0 Workflow Graph                     │
│                                                              │
│  START ──► security_checkpoint ──┬─► orchestrator_node       │
│                                  │       │         │         │
│                                  │       ▼         ▼         │
│                    security_event │  resume_review  mock_     │
│                         _node    │    _node     interviewer   │
│                           │      │       │       _node       │
│                           ▼      │       ▼      ▲  │         │
│                        end_node◄─┘  prompt_for  │  ▼         │
│                           ▲         _interview  │ get_user   │
│                           │           │    │    │ _answer    │
│                           └───────────┘    └────┘  _node     │
└──────────────────────────────────────────────────────────────┘
```

### Agents

| Agent | Role |
|---|---|
| `orchestrator_agent` | Routes user intent to the correct sub-agent |
| `resume_reviewer_agent` | Reviews resumes, suggests templates, searches jobs (via MCP) |
| `mock_interviewer_agent` | Conducts multi-turn interviews, scores performance (via MCP) |

### MCP Server Tools

| Tool | Description |
|---|---|
| `search_jobs` | Search entry-level jobs by keyword & location |
| `suggest_resume_templates` | Industry-specific resume structure recommendations |
| `log_interview_feedback` | Log mock interview score & feedback |

---

## 📂 Project Structure

```
career-bridge/
├── app/
│   ├── __init__.py              # Exports the workflow as `app`
│   ├── agent.py                 # Workflow graph, agents, security checkpoint
│   ├── agent_runtime_app.py     # Agent Runtime deployment wrapper
│   ├── config.py                # Environment-driven configuration
│   ├── mcp_server.py            # MCP Server (stdio transport)
│   └── app_utils/               # Telemetry & typing helpers
├── tests/
│   ├── unit/
│   ├── integration/
│   └── eval/
├── assets/                      # Workflow diagram & banner images
├── Makefile                     # Dev workflow targets
├── pyproject.toml               # Dependencies (pinned ranges)
├── .env                         # API keys (not committed)
└── audit.log                    # Runtime security audit log (auto-generated)
```

---

## 🚀 Quick Start

### Prerequisites
- Python ≥ 3.11
- [uv](https://docs.astral.sh/uv/) package manager
- A [Google AI Studio](https://aistudio.google.com/) API key

### 1. Install Dependencies

```bash
uv sync --all-groups
```

### 2. Set Up Environment

```bash
cp .env.example .env
# Edit .env and add your GOOGLE_API_KEY
```

### 3. Launch the Playground

```bash
# Using ADK CLI
uv run adk web --port 18081 app

# Or using agents-cli
agents-cli playground
```

### 4. Test It

Open [http://localhost:18081](http://localhost:18081) in your browser and try:

- *"Review my resume for a junior Python developer role"*
- *"Start a mock interview for a data analyst position"*
- *"Search for entry-level cloud engineering jobs"*

---

## 🔒 Security

The `security_checkpoint` workflow node runs **before** any agent processes the user's input:

1. **Prompt Injection Detection** — Blocks known injection patterns (configurable via `config.injection_detection_enabled`)
2. **PII Redaction** — Scrubs emails, phone numbers, SSNs, credit card numbers, and street addresses (configurable via `config.pii_redaction_enabled`)
3. **Domain Filtering** — Rejects off-topic requests outside the career coaching domain
4. **Audit Logging** — Every request is logged as structured JSON to `audit.log`

---

## 🛠️ Development

| Command | Description |
|---|---|
| `make install` | Install all dependencies |
| `make lint` | Run ruff linter with auto-fix |
| `make typecheck` | Run ty type checker |
| `make test` | Run unit & integration tests |
| `make playground` | Launch local dev playground |
| `make clean` | Remove caches and artifacts |

---

## 📋 Configuration

All settings are managed via environment variables (loaded from `.env`):

| Variable | Default | Description |
|---|---|---|
| `GOOGLE_API_KEY` | *(required)* | Google AI Studio API key |
| `GOOGLE_GENAI_USE_VERTEXAI` | `False` | Set to `True` for Vertex AI |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Model to use |

---

## 📄 License

Apache 2.0 — See [LICENSE](LICENSE) for details.
