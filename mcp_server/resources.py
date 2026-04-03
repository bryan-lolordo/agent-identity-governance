"""
MCP Resource handlers and definitions.

Resources expose read-only data:
- registry: The full agent registry
- policies: Security policies
- team-directory: Org chart and platform ownership
- governance-checklist: Required fields for good standing
"""
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp_server.types import ResourceDefinition

REGISTRY_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "registry_output.json")


# ────────────────────────────────────────────
# Handlers
# ────────────────────────────────────────────

async def handle_registry_resource(**kwargs) -> str:
    """Return the current agent registry as JSON."""
    if os.path.exists(REGISTRY_PATH):
        with open(REGISTRY_PATH, "r") as f:
            return f.read()
    return json.dumps({"error": "No registry found. Run discovery first."})


async def handle_policies_resource(**kwargs) -> str:
    """Return the security policies."""
    from data_sources.environment import SECURITY_POLICIES
    return json.dumps({"policies": SECURITY_POLICIES})


async def handle_team_directory_resource(**kwargs) -> str:
    """Return the team directory."""
    from data_sources.environment import TEAM_DIRECTORY
    return json.dumps({"team_directory": TEAM_DIRECTORY})


async def handle_governance_checklist_resource(**kwargs) -> str:
    """Return the governance checklist."""
    from state import GOVERNANCE_CHECKLIST
    return json.dumps({"checklist": GOVERNANCE_CHECKLIST})


# ────────────────────────────────────────────
# Resource Definitions
# ────────────────────────────────────────────

ALL_RESOURCES = [
    ResourceDefinition(
        uri="ais://registry",
        name="Agent Registry",
        description="The current agent registry from the last discovery run. Contains all discovered agents with metadata, classification, ownership, and governance status.",
        handler=handle_registry_resource,
    ),
    ResourceDefinition(
        uri="ais://policies",
        name="Security Policies",
        description="The security policies used for access review. 8 rules covering PII access, ownership, financial systems, shadow AI, production write access, audit logging, API keys, and data classification.",
        handler=handle_policies_resource,
    ),
    ResourceDefinition(
        uri="ais://team-directory",
        name="Team Directory",
        description="Organizational team directory mapping departments to platform ownership, team leads, members, and managers. Used for ownership assignment.",
        handler=handle_team_directory_resource,
    ),
    ResourceDefinition(
        uri="ais://governance-checklist",
        name="Governance Checklist",
        description="The static list of 9 required fields for an agent to be in good standing: agent_name, description, agent_type, data_sensitivity, risk_score, shadow_ai, owner, backup_owner, department.",
        handler=handle_governance_checklist_resource,
    ),
]

RESOURCE_CATEGORIES = {
    "registry": [ALL_RESOURCES[0]],
    "configuration": ALL_RESOURCES[1:],
}
