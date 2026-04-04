"""
Graph 1: Discovery & Enrichment.

Three phases + critique loop:
  Phase 1 — Discovery orchestrator → parallel scanner fan-out → raw findings merge
  Phase 2 — Registry node assigns unique IDs
  Phase 3 — Enrichment orchestrator → parallel specialist fan-out → critique → merge
             Critique validates enrichment quality. Rejected updates get re-enriched
             with feedback (max 2 retries), then merged.

Flow:
  START
    → discovery_orchestrator
    → [execute_scanner, ...] (parallel via Send)
    → register_agents
    → enrichment_orchestrator
    → [execute_enrichment, ...] (parallel via Send)
    → critique_enrichments
    → route_after_critique
        ├── rejected → execute_enrichment (retry with feedback) → critique again
        └── approved → merge_enrichments
    → summarize
  END
"""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import RetryPolicy, Send
from langgraph.graph import StateGraph, START, END
from state import DiscoveryState

from discovery.nodes.orchestrator import discovery_orchestrator, route_to_scanners
from discovery.nodes.scanners import execute_scanner
from discovery.nodes.registry import register_agents
from discovery.nodes.enrichment import (
    enrichment_orchestrator,
    route_to_enrichment,
    execute_enrichment,
    critique_enrichments,
    route_after_critique,
    merge_enrichments,
)
from discovery.nodes.summarize import summarize


# ════════════════════════════════════════════
# ROUTING HELPERS
# ════════════════════════════════════════════

def route_to_enrichment_or_summarize(state: DiscoveryState):
    """If enrichment_plan has specs, fan out to specialists.
    If None/empty (all agents already complete), skip to summarize."""
    plan = state.get("enrichment_plan")
    if not plan:
        return [Send("summarize", state)]
    return route_to_enrichment(state)


# ════════════════════════════════════════════
# GRAPH CONSTRUCTION
# ════════════════════════════════════════════

retry = RetryPolicy(max_attempts=3)
workflow = StateGraph(DiscoveryState)

# ── Phase 1: Discovery ──
workflow.add_node("discovery_orchestrator", discovery_orchestrator, retry_policy=retry)
workflow.add_node("execute_scanner", execute_scanner, retry_policy=retry)

# ── Phase 2: Registry ──
workflow.add_node("register_agents", register_agents)

# ── Phase 3: Enrichment ──
workflow.add_node("enrichment_orchestrator", enrichment_orchestrator, retry_policy=retry)
workflow.add_node("execute_enrichment", execute_enrichment, retry_policy=retry)
workflow.add_node("critique_enrichments", critique_enrichments, retry_policy=retry)
workflow.add_node("merge_enrichments", merge_enrichments)

# ── Output ──
workflow.add_node("summarize", summarize, retry_policy=retry)


# ════════════════════════════════════════════
# EDGES
# ════════════════════════════════════════════

# Entry → discovery orchestrator analyzes environment and builds scanner plan
workflow.add_edge(START, "discovery_orchestrator")

# Discovery orchestrator → parallel scanner fan-out via Send
workflow.add_conditional_edges(
    "discovery_orchestrator",
    route_to_scanners,
    ["execute_scanner"],
)

# All parallel scanners fan back into registry
workflow.add_edge("execute_scanner", "register_agents")

# Registry → enrichment orchestrator analyzes gaps
workflow.add_edge("register_agents", "enrichment_orchestrator")

# Enrichment orchestrator → fan out to specialists OR skip to summarize
workflow.add_conditional_edges(
    "enrichment_orchestrator",
    route_to_enrichment_or_summarize,
    ["execute_enrichment", "summarize"],
)

# All parallel enrichment specialists fan back into critique
workflow.add_edge("execute_enrichment", "critique_enrichments")

# Critique → approved go to merge, rejected go back to execute_enrichment
workflow.add_conditional_edges(
    "critique_enrichments",
    route_after_critique,
    ["execute_enrichment", "merge_enrichments"],
)

# Merge → summarize
workflow.add_edge("merge_enrichments", "summarize")

# Summarize → END
workflow.add_edge("summarize", END)


# ════════════════════════════════════════════
# COMPILATION
# ════════════════════════════════════════════

checkpointer = MemorySaver()

# compile without checkpointer for LangGraph Platform
graph = workflow.compile()

# compile with checkpointer for local run.py usage
graph_local = workflow.compile(checkpointer=checkpointer)
