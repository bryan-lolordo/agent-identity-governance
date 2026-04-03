"""
Graph 2: Access Review & Certification.

Takes the completed registry from Graph 1 and reviews every agent's access
against security policies. Produces an audit-ready certification report.

Flow:
  START
    → review_orchestrator
    → [execute_reviewer, execute_reviewer, ...] (parallel via Send)
    → generate_certification_report
  END
"""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import RetryPolicy
from langgraph.graph import StateGraph, START, END
from state import AccessReviewState

from access_review.nodes.review import (
    review_orchestrator,
    route_to_reviewers,
    execute_reviewer,
)
from access_review.nodes.report import generate_certification_report

retry = RetryPolicy(max_attempts=3)
workflow = StateGraph(AccessReviewState)

# ── Nodes ──
workflow.add_node("review_orchestrator", review_orchestrator, retry_policy=retry)
workflow.add_node("execute_reviewer", execute_reviewer, retry_policy=retry)
workflow.add_node("generate_certification_report", generate_certification_report, retry_policy=retry)

# ── Edges ──

# Entry → review orchestrator analyzes registry + policies, builds reviewer plan
workflow.add_edge(START, "review_orchestrator")

# Review orchestrator → parallel reviewer fan-out via Send
workflow.add_conditional_edges(
    "review_orchestrator",
    route_to_reviewers,
    ["execute_reviewer"],
)

# All parallel reviewers fan back into certification report
workflow.add_edge("execute_reviewer", "generate_certification_report")

# Report → END
workflow.add_edge("generate_certification_report", END)


# ════════════════════════════════════════════
# COMPILATION
# ════════════════════════════════════════════

checkpointer = MemorySaver()

# compile without checkpointer for LangGraph Platform
graph = workflow.compile()

# compile with checkpointer for local run.py usage
graph_local = workflow.compile(checkpointer=checkpointer)
