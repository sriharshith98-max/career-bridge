# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import datetime
import json
import re
from typing import Any
from pydantic import BaseModel, Field

from google.adk import Agent, Workflow, Context, Event
from google.adk.workflow import node
from google.adk.events import RequestInput
from google.adk.tools import AgentTool, McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.models import Gemini
from google.genai import types
from mcp import StdioServerParameters

import os
import sys

from app.config import config

# -----------------------------------------------------------------------------
# MCP Toolset — connects sub-agents to the CareerBridge MCP Server (stdio)
# -----------------------------------------------------------------------------

_mcp_server_script = os.path.join(os.path.dirname(__file__), "mcp_server.py")

career_mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[_mcp_server_script],
        ),
        timeout=10.0,
    ),
)

# -----------------------------------------------------------------------------
# 1. State Schema Definition
# -----------------------------------------------------------------------------

class CareerBridgeState(BaseModel):
    """Workflow state shared across all agents and nodes."""
    user_request: str = ""
    resume_text: str = ""
    job_target: str = ""
    resume_feedback: str = ""
    interview_history: list[dict] = Field(default_factory=list)
    interview_question: str = ""
    current_turn: int = 0
    max_turns: int = 3
    is_complete: bool = False
    audit_log: list[str] = Field(default_factory=list)

# -----------------------------------------------------------------------------
# 2. Agent Initialization & Configuration
# -----------------------------------------------------------------------------

model_inst = Gemini(
    model=config.model,
    retry_options=types.HttpRetryOptions(attempts=3),
)

# A. Specialized sub-agent: Resume Reviewer
resume_reviewer_agent = Agent(
    name="resume_reviewer_agent",
    model=model_inst,
    instruction=(
        "You are a professional resume reviewer and career coach. "
        "Analyze the candidate's resume text, evaluate its structure, formatting, clarity, "
        "and how well it targets their desired job roles. Provide specific, actionable feedback "
        "and suggestions for improvement. Be encouraging but direct. "
        "Use the suggest_resume_templates tool to recommend industry-specific resume structures. "
        "Use the search_jobs tool to find matching entry-level positions for the candidate."
    ),
    tools=[career_mcp_toolset],
)

# B. Specialized sub-agent: Mock Interviewer
mock_interviewer_agent = Agent(
    name="mock_interviewer_agent",
    model=model_inst,
    instruction=(
        "You are an expert mock interviewer. "
        "Your goal is to conduct an interactive mock interview for the candidate's target job role. "
        "You must ask one clear professional question at a time. "
        "Read the previous interview history to assess the candidate's answers and ask relevant follow-up "
        "or new questions. If the maximum number of turns has been reached, summarize the interview, "
        "provide constructive feedback on their performance, and give a score out of 100. "
        "Use the log_interview_feedback tool to record the final evaluation."
    ),
    tools=[career_mcp_toolset],
)

# C. Orchestrator Agent (uses AgentTools to delegate tasks)
orchestrator_agent = Agent(
    name="orchestrator_agent",
    model=model_inst,
    instruction=(
        "You are the CareerBridge Orchestrator. "
        "Your role is to understand the job seeker's request. "
        "If they want their resume reviewed, delegate to resume_reviewer_agent. "
        "If they want a mock interview, delegate to mock_interviewer_agent. "
        "If they ask for anything else, reply politely that you specialize in resume reviews, job searches, "
        "and mock interviews."
    ),
    tools=[
        AgentTool(agent=resume_reviewer_agent),
        AgentTool(agent=mock_interviewer_agent),
    ],
)

# -----------------------------------------------------------------------------
# 3. Workflow Function Nodes
# -----------------------------------------------------------------------------

# Audit log file path (project-level)
_AUDIT_LOG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "audit.log")


def _write_audit_file(entry: dict) -> None:
    """Append a structured JSON audit record to disk."""
    try:
        with open(_AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except OSError:
        pass  # Non-fatal — audit file write should never crash the workflow


def security_checkpoint(ctx: Context, node_input: str) -> str:
    """Security filter to scrub PII, block injection, and log auditing decisions.

    Behaviour is governed by ``config.pii_redaction_enabled`` and
    ``config.injection_detection_enabled`` so that each check can be
    independently toggled at deploy-time.
    """
    cleaned_input = node_input.lower()

    # ── 1. Prompt Injection Keyword Detection ────────────────────────────
    injection_keywords = [
        "ignore previous instructions",
        "system prompt",
        "override instructions",
        "bypass security",
        "disregard all prior",
        "you are now",
        "act as an unrestricted",
    ]
    is_injection = (
        config.injection_detection_enabled
        and any(kw in cleaned_input for kw in injection_keywords)
    )

    # ── 2. PII Scrubbing (regex-based, config-gated) ─────────────────────
    pii_patterns = {
        "EMAIL":       r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
        "PHONE":       r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",
        "SSN":         r"\b\d{3}-\d{2}-\d{4}\b",
        "CREDIT_CARD": r"\b(?:\d[ -]*?){13,19}\b",
        "ADDRESS":     r"\b\d{1,5}\s+\w+\s+(?:St|Ave|Blvd|Dr|Rd|Ln|Ct|Way)\b",
    }

    scrubbed_input = node_input
    pii_types_found: list[str] = []

    if config.pii_redaction_enabled:
        for pii_label, pattern in pii_patterns.items():
            if re.search(pattern, scrubbed_input, re.IGNORECASE):
                pii_types_found.append(pii_label)
            scrubbed_input = re.sub(
                pattern, f"[{pii_label}_REDACTED]", scrubbed_input
            )

    # ── 3. Domain-Specific Rule: Career relevancy filter ─────────────────
    career_terms = [
        "job", "resume", "cv", "interview", "career", "work",
        "hiring", "apply", "employer", "candidate", "role",
        "skill", "experience", "cover letter", "portfolio",
        "salary", "internship", "position", "recruit",
    ]
    is_career_related = any(term in cleaned_input for term in career_terms)

    # ── 4. Build structured audit entry ──────────────────────────────────
    audit_entry: dict = {
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
        "input_length": len(node_input),
        "injection_detected": is_injection,
        "pii_scrubbed": bool(pii_types_found),
        "pii_types": pii_types_found,
        "career_related": is_career_related,
    }

    if is_injection:
        severity = "WARNING"
        audit_entry["decision"] = "BLOCKED"
        audit_entry["reason"] = "Prompt injection attempt detected."
        ctx.route = "SECURITY_EVENT"
        output_msg = (
            "⚠️ Security Check Failed: Your message was flagged as a "
            "potential prompt-injection attempt and has been blocked."
        )
    elif not is_career_related:
        severity = "INFO"
        audit_entry["decision"] = "BLOCKED"
        audit_entry["reason"] = "Request is outside career-bridge domain."
        ctx.route = "SECURITY_EVENT"
        output_msg = (
            "This agent only supports job-search, resume-review, or "
            "mock-interview requests. Please ask a career-related question."
        )
    else:
        severity = "INFO"
        audit_entry["decision"] = "PASSED"
        ctx.route = "SAFE"
        output_msg = scrubbed_input

    audit_entry["severity"] = severity

    # Persist to in-workflow state
    audit_log = ctx.state.get("audit_log", [])
    audit_log.append(f"[{severity}] {json.dumps(audit_entry)}")
    ctx.state["audit_log"] = audit_log

    # Persist to on-disk audit log
    _write_audit_file(audit_entry)

    return output_msg


def security_event_node(ctx: Context, node_input: str) -> str:
    """Pass-through node to format security event responses."""
    return node_input


@node(rerun_on_resume=True)
async def orchestrator_node(ctx: Context, node_input: str) -> str:
    """Orchestrates flow by delegating user requests using LLM assessment."""
    if ctx.state.get("interview_question") and not ctx.state.get("is_complete"):
        # Resuming interview turn, route directly to interview node
        ctx.route = "mock_interview"
        return node_input

    # Routing decision based on input keywords
    cleaned = node_input.lower()
    if "resume" in cleaned or "cv" in cleaned:
        ctx.route = "resume_review"
    elif "interview" in cleaned or "mock" in cleaned:
        ctx.route = "mock_interview"
    else:
        # Let the orchestrator agent handle general career queries
        ctx.route = "end"

    # Run the orchestrator agent for a response
    result = await ctx.run_node(orchestrator_agent, node_input=node_input)
    return str(result)


@node(rerun_on_resume=True)
async def resume_review_node(ctx: Context, node_input: str) -> str:
    """Triggers the ResumeReviewer sub-agent."""
    ctx.state["resume_text"] = node_input or ""
    feedback = await ctx.run_node(resume_reviewer_agent, node_input=node_input)
    feedback_str = str(feedback or "")
    ctx.state["resume_feedback"] = feedback_str
    return feedback_str


@node(rerun_on_resume=True)
def prompt_for_interview_node(ctx: Context, node_input: str) -> Any:
    """HITL Checkpoint: Asks user if they would like to practice a mock interview."""
    if ctx.resume_inputs:
        user_response = list(ctx.resume_inputs.values())[0]
        if "yes" in str(user_response).lower():
            ctx.route = "yes"
            return "Preparing your mock interview..."
        else:
            ctx.route = "no"
            return "Resume review complete. Let me know if you need anything else!"

    return RequestInput(
        message="Would you like to start a mock interview based on this resume feedback? (yes/no)"
    )


@node(rerun_on_resume=True)
async def mock_interviewer_node(ctx: Context, node_input: str) -> str:
    """Manages the mock interview question generation and final scoring."""
    current_turn = ctx.state.setdefault("current_turn", 0)
    max_turns = ctx.state.setdefault("max_turns", 3)
    history = ctx.state.setdefault("interview_history", [])

    if current_turn >= max_turns:
        prompt = (
            f"Generate final feedback and mock interview evaluation score out of 100 based on the "
            f"interview history: {json.dumps(history)}"
        )
        feedback = await ctx.run_node(mock_interviewer_agent, node_input=prompt)
        feedback_str = str(feedback or "")
        ctx.state["is_complete"] = True
        ctx.route = "END"
        return feedback_str

    prompt = (
        f"Generate question {current_turn + 1} of {max_turns} for the candidate. "
        f"Interview history: {json.dumps(history)}"
    )
    question = await ctx.run_node(mock_interviewer_agent, node_input=prompt)
    question_str = str(question or "")
    ctx.state["interview_question"] = question_str
    ctx.route = "WAIT_FOR_ANSWER"
    return question_str


@node(rerun_on_resume=True)
def get_user_answer_node(ctx: Context, node_input: str) -> Any:
    """HITL Checkpoint: Captures the user's answer to the mock interview question."""
    if ctx.resume_inputs:
        user_answer = list(ctx.resume_inputs.values())[0]

        # Save user response
        history = ctx.state.get("interview_history", [])
        history.append({
            "question": ctx.state.get("interview_question", ""),
            "answer": user_answer
        })
        ctx.state["interview_history"] = history
        ctx.state["current_turn"] = ctx.state.get("current_turn", 0) + 1

        return f"Logged answer for turn {ctx.state['current_turn']}."

    question = ctx.state.get("interview_question", "Please answer the question.")
    return RequestInput(
        message=f"Question: {question}\n\nYour Answer:"
    )


def end_node(ctx: Context, node_input: str) -> str:
    """Workflow completion node."""
    return node_input

# -----------------------------------------------------------------------------
# 4. ADK Workflow Compilation
# -----------------------------------------------------------------------------

root_agent = Workflow(
    name="career_bridge_workflow",
    state_schema=CareerBridgeState,
    edges=[
        ("START", security_checkpoint),
        (security_checkpoint, {"SAFE": orchestrator_node, "SECURITY_EVENT": security_event_node}),
        (orchestrator_node, {"resume_review": resume_review_node, "mock_interview": mock_interviewer_node, "end": end_node}),
        (resume_review_node, prompt_for_interview_node),
        (prompt_for_interview_node, {"yes": mock_interviewer_node, "no": end_node}),
        (mock_interviewer_node, {"WAIT_FOR_ANSWER": get_user_answer_node, "END": end_node}),
        (get_user_answer_node, mock_interviewer_node),
        (security_event_node, end_node),
    ],
)

app = root_agent

