"""
MCP Tool handlers and definitions.

Tools are actions a client can invoke:
- discovery: Run the discovery & enrichment pipeline
- review: Run access review & certification
- registry: Query, inspect, and update agents
"""
import sys
import os
import json
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp_server.types import ToolDefinition

logger = logging.getLogger("ais.mcp.tools")

REGISTRY_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "registry_output.json")


def _load_registry() -> list[dict]:
    """Load the registry from disk."""
    if not os.path.exists(REGISTRY_PATH):
        return []
    with open(REGISTRY_PATH, "r") as f:
        return json.load(f)


def _save_registry(registry: list[dict]):
    """Save the registry to disk."""
    with open(REGISTRY_PATH, "w") as f:
        json.dump(registry, f, indent=2, default=str)


# ────────────────────────────────────────────
# Handlers
# ────────────────────────────────────────────

async def handle_run_discovery(environment_config: str = "", **kwargs) -> dict:
    """Run the full discovery & enrichment pipeline."""
    from discovery.graph import graph as discovery_graph
    from data_sources.environment import ENVIRONMENT_CONFIG, TEAM_DIRECTORY
    from state import GOVERNANCE_CHECKLIST

    config = environment_config or ENVIRONMENT_CONFIG

    final_state = {
        "raw_findings": [],
        "enrichment_updates": [],
    }

    for chunk in discovery_graph.stream(
        {
            "environment_config": config,
            "team_directory": TEAM_DIRECTORY,
            "governance_checklist": GOVERNANCE_CHECKLIST,
        },
        config={"configurable": {"thread_id": "mcp-discovery-1"}},
        stream_mode="updates",
    ):
        for node_name, node_output in chunk.items():
            if not node_output:
                continue
            for key, value in node_output.items():
                if key in ("raw_findings", "enrichment_updates") and isinstance(value, list):
                    final_state.setdefault(key, []).extend(value)
                else:
                    final_state[key] = value

    registry = final_state.get("registry", [])
    _save_registry(registry)

    return {
        "agents_discovered": len(registry),
        "scan_summary": final_state.get("scan_summary", ""),
        "unresolved_gaps": final_state.get("unresolved_gaps"),
    }


async def handle_run_access_review(registry_path: str = "", **kwargs) -> dict:
    """Run access review against the agent registry."""
    from access_review.graph import graph as review_graph
    from data_sources.environment import SECURITY_POLICIES

    path = registry_path or REGISTRY_PATH
    if not os.path.exists(path):
        return {"error": "No registry found. Run discovery first."}

    with open(path, "r") as f:
        registry = json.load(f)

    final_state = {
        "review_findings": [],
    }

    for chunk in review_graph.stream(
        {
            "registry": registry,
            "security_policies": SECURITY_POLICIES,
        },
        config={"configurable": {"thread_id": "mcp-review-1"}},
        stream_mode="updates",
    ):
        for node_name, node_output in chunk.items():
            if not node_output:
                continue
            for key, value in node_output.items():
                if key == "review_findings" and isinstance(value, list):
                    final_state.setdefault(key, []).extend(value)
                else:
                    final_state[key] = value

    findings = final_state.get("review_findings", [])
    approved = [f for f in findings if f.get("finding_type") == "approved"]
    violations = [f for f in findings if f.get("finding_type") != "approved"]

    return {
        "agents_reviewed": len(registry),
        "total_findings": len(findings),
        "approved": len(approved),
        "violations": len(violations),
        "certification_report": final_state.get("certification_report", ""),
    }


async def handle_get_agent(agent_id: str, **kwargs) -> dict:
    """Get details for a specific agent by ID."""
    registry = _load_registry()
    if not registry:
        return {"error": "No registry found. Run discovery first."}

    for agent in registry:
        if agent.get("agent_id") == agent_id:
            return agent

    return {"error": f"Agent '{agent_id}' not found in registry."}


async def handle_get_governance_status(**kwargs) -> dict:
    """Check governance checklist completion across all agents."""
    from state import GOVERNANCE_CHECKLIST

    registry = _load_registry()
    if not registry:
        return {"error": "No registry found. Run discovery first."}

    complete = []
    incomplete = []
    for agent in registry:
        missing = [f for f in GOVERNANCE_CHECKLIST if not agent.get(f)]
        entry = {
            "agent_id": agent.get("agent_id"),
            "agent_name": agent.get("agent_name") or "(unnamed)",
            "platform": agent.get("platform"),
        }
        if missing:
            entry["missing_fields"] = missing
            incomplete.append(entry)
        else:
            complete.append(entry)

    return {
        "total_agents": len(registry),
        "complete": len(complete),
        "incomplete": len(incomplete),
        "checklist": GOVERNANCE_CHECKLIST,
        "complete_agents": complete,
        "agents_with_gaps": incomplete,
    }


async def handle_update_agent(agent_id: str, **kwargs) -> dict:
    """Update specific fields on an agent in the registry."""
    registry = _load_registry()
    if not registry:
        return {"error": "No registry found. Run discovery first."}

    # find the agent
    target = None
    for agent in registry:
        if agent.get("agent_id") == agent_id:
            target = agent
            break

    if target is None:
        return {"error": f"Agent '{agent_id}' not found in registry."}

    # updatable fields
    updatable = {
        "agent_name", "description", "permissions", "data_access", "invokers",
        "agent_type", "data_sensitivity", "risk_score", "shadow_ai",
        "owner", "backup_owner", "department", "ownership_confidence",
    }

    updated_fields = []
    for field, value in kwargs.items():
        if field in updatable and value is not None:
            target[field] = value
            updated_fields.append(field)

    if not updated_fields:
        return {"error": "No valid fields provided to update.", "updatable_fields": sorted(updatable)}

    _save_registry(registry)

    return {
        "agent_id": agent_id,
        "updated_fields": updated_fields,
        "agent": target,
    }


# ────────────────────────────────────────────
# Tool Definitions
# ────────────────────────────────────────────

DISCOVERY_TOOLS = [
    ToolDefinition(
        name="run_discovery",
        description="Run the full AI agent discovery & enrichment pipeline. Scans cloud platforms (AWS, Azure, GCP, Salesforce) for AI agents, registers them with unique IDs, and enriches with classification, ownership, and shadow AI assessment.",
        parameters={
            "type": "object",
            "properties": {
                "environment_config": {
                    "type": "string",
                    "description": "Optional custom environment config. Uses default Acme Corp config if not provided.",
                },
            },
        },
        handler=handle_run_discovery,
        category="discovery",
    ),
]

REVIEW_TOOLS = [
    ToolDefinition(
        name="run_access_review",
        description="Run access review & certification against the agent registry. Reviews permissions against security policies, flags violations, detects indirect access paths, and generates an audit-ready certification report.",
        parameters={
            "type": "object",
            "properties": {
                "registry_path": {
                    "type": "string",
                    "description": "Path to registry JSON file. Uses last discovery output if not provided.",
                },
            },
        },
        handler=handle_run_access_review,
        category="review",
    ),
]

REGISTRY_TOOLS = [
    ToolDefinition(
        name="get_agent",
        description="Get full details for a specific agent by its ID (e.g., AIS-00001). Returns all metadata, classification, ownership, and governance status.",
        parameters={
            "type": "object",
            "properties": {
                "agent_id": {
                    "type": "string",
                    "description": "The agent ID (e.g., AIS-00001)",
                },
            },
            "required": ["agent_id"],
        },
        handler=handle_get_agent,
        category="registry",
    ),
    ToolDefinition(
        name="get_governance_status",
        description="Check governance checklist completion across all agents. Shows which agents are fully governed and which have gaps in required fields.",
        parameters={"type": "object", "properties": {}},
        handler=handle_get_governance_status,
        category="registry",
    ),
    ToolDefinition(
        name="update_agent",
        description="Update specific fields on an agent in the registry. Can update: agent_name, description, agent_type, data_sensitivity, risk_score, shadow_ai, owner, backup_owner, department, ownership_confidence, permissions, data_access, invokers.",
        parameters={
            "type": "object",
            "properties": {
                "agent_id": {
                    "type": "string",
                    "description": "The agent ID to update (e.g., AIS-00001)",
                },
                "agent_name": {"type": "string", "description": "Updated agent name"},
                "description": {"type": "string", "description": "Updated description"},
                "agent_type": {
                    "type": "string",
                    "enum": ["autonomous", "copilot", "workflow", "script", "undetermined"],
                    "description": "Updated agent type",
                },
                "data_sensitivity": {
                    "type": "string",
                    "enum": ["public", "internal", "confidential", "restricted"],
                    "description": "Updated data sensitivity",
                },
                "risk_score": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "critical"],
                    "description": "Updated risk score",
                },
                "shadow_ai": {"type": "boolean", "description": "Updated shadow AI status"},
                "owner": {"type": "string", "description": "Updated primary owner"},
                "backup_owner": {"type": "string", "description": "Updated backup owner"},
                "department": {"type": "string", "description": "Updated department"},
                "ownership_confidence": {
                    "type": "string",
                    "enum": ["high", "low", "unassignable"],
                    "description": "Updated ownership confidence",
                },
            },
            "required": ["agent_id"],
        },
        handler=handle_update_agent,
        category="registry",
    ),
]

ALL_TOOLS = [*DISCOVERY_TOOLS, *REVIEW_TOOLS, *REGISTRY_TOOLS]

TOOL_CATEGORIES = {
    "discovery": DISCOVERY_TOOLS,
    "review": REVIEW_TOOLS,
    "registry": REGISTRY_TOOLS,
}
