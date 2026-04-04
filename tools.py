"""
Structured tool definitions for Agent Identity Security project.

Two types of tools:
1. ACTION tools — what agents use to do their work (scan platforms, look up data).
   In production, action tools call real platform APIs.
2. REPORTING tools — how agents communicate structured results back.
   LangGraph extracts data directly from these tool calls (same pattern as
   report_finding in V2 code review — no JSON parsing, no free-text extraction).

Action tools are grouped by role so the orchestrator can assign them to AgentSpecs.
"""


# ===========================================================================
# ACTION TOOLS — grouped by role (what agents use to do their work)
# ===========================================================================

# ---------------------------------------------------------------------------
# Phase 1: Scanner Action Tools
# ---------------------------------------------------------------------------

AWS_SCANNER_TOOLS = [
    {
        "name": "scan_bedrock_agents",
        "description": "List all AWS Bedrock agents in the target accounts. Returns agent configs, foundation models, knowledge bases, and guardrails.",
        "input_schema": {
            "type": "object",
            "properties": {
                "account_ids": {"type": "array", "items": {"type": "string"}, "description": "AWS account IDs to scan"},
            },
            "required": ["account_ids"],
        },
    },
    {
        "name": "scan_lambda_functions",
        "description": "Scan Lambda functions for LLM API keys in environment variables and AI-related IAM permissions. Identifies potential rogue AI agents.",
        "input_schema": {
            "type": "object",
            "properties": {
                "account_ids": {"type": "array", "items": {"type": "string"}, "description": "AWS account IDs to scan"},
            },
            "required": ["account_ids"],
        },
    },
    {
        "name": "scan_sagemaker_endpoints",
        "description": "List active SageMaker endpoints that may be serving AI agent models.",
        "input_schema": {
            "type": "object",
            "properties": {
                "account_ids": {"type": "array", "items": {"type": "string"}, "description": "AWS account IDs to scan"},
            },
            "required": ["account_ids"],
        },
    },
    {
        "name": "scan_iam_for_ai_permissions",
        "description": "Scan IAM roles and policies for permissions related to AI services (Bedrock, SageMaker, external LLM APIs).",
        "input_schema": {
            "type": "object",
            "properties": {
                "account_ids": {"type": "array", "items": {"type": "string"}, "description": "AWS account IDs to scan"},
            },
            "required": ["account_ids"],
        },
    },
]

AZURE_SCANNER_TOOLS = [
    {
        "name": "scan_copilot_studio",
        "description": "List all Copilot Studio agents in the Azure tenant. Returns agent configs, connected data sources, and user access.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string", "description": "Azure tenant ID to scan"},
            },
            "required": ["tenant_id"],
        },
    },
    {
        "name": "scan_azure_openai_deployments",
        "description": "List Azure OpenAI Service deployments that may be backing AI agents.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string", "description": "Azure tenant ID to scan"},
            },
            "required": ["tenant_id"],
        },
    },
    {
        "name": "scan_logic_apps",
        "description": "Scan Azure Logic Apps for workflows that call AI/LLM endpoints.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string", "description": "Azure tenant ID to scan"},
            },
            "required": ["tenant_id"],
        },
    },
]

GCP_SCANNER_TOOLS = [
    {
        "name": "scan_vertex_agents",
        "description": "List Vertex AI agents and conversation profiles in the GCP project.",
        "input_schema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string", "description": "GCP project ID to scan"},
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "scan_cloud_functions",
        "description": "Scan Cloud Functions for LLM API keys in environment variables and AI-related service account permissions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string", "description": "GCP project ID to scan"},
            },
            "required": ["project_id"],
        },
    },
]

SALESFORCE_SCANNER_TOOLS = [
    {
        "name": "scan_einstein_bots",
        "description": "List Einstein Bots deployed in Salesforce Service Cloud. Returns bot configs, connected objects, and channel access.",
        "input_schema": {
            "type": "object",
            "properties": {
                "org_id": {"type": "string", "description": "Salesforce org ID to scan"},
            },
            "required": ["org_id"],
        },
    },
    {
        "name": "scan_agentforce",
        "description": "List Agentforce agents in the Salesforce org. Returns agent configs, actions, and data access.",
        "input_schema": {
            "type": "object",
            "properties": {
                "org_id": {"type": "string", "description": "Salesforce org ID to scan"},
            },
            "required": ["org_id"],
        },
    },
    {
        "name": "scan_salesforce_flows",
        "description": "Scan Salesforce Flows for AI-powered automations (Einstein GPT, prompt templates, LLM invocations).",
        "input_schema": {
            "type": "object",
            "properties": {
                "org_id": {"type": "string", "description": "Salesforce org ID to scan"},
            },
            "required": ["org_id"],
        },
    },
]

MCP_CONNECTOR_TOOLS = [
    {
        "name": "scan_mcp_connector",
        "description": "Connect to an external MCP platform connector and pull all registered AI agents. Returns agents in the same format as other platform scanners.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
]

# ---------------------------------------------------------------------------
# Phase 3: Enrichment Action Tools
# ---------------------------------------------------------------------------

CLASSIFIER_TOOLS = [
    {
        "name": "lookup_agent_metadata",
        "description": "Look up detailed metadata for a registered agent by ID. Returns raw_metadata, permissions, and any platform-specific context.",
        "input_schema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "The registered agent ID to look up"},
            },
            "required": ["agent_id"],
        },
    },
    {
        "name": "check_data_sources",
        "description": "Identify what data sources an agent can reach based on its permissions and platform config.",
        "input_schema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "The registered agent ID"},
                "permissions": {"type": "array", "items": {"type": "string"}, "description": "The agent's known permissions"},
            },
            "required": ["agent_id"],
        },
    },
]

OWNERSHIP_TOOLS = [
    {
        "name": "lookup_team_directory",
        "description": "Look up the team directory to find team members, managers, and department mappings.",
        "input_schema": {
            "type": "object",
            "properties": {
                "department": {"type": "string", "description": "Department name to look up"},
                "platform": {"type": "string", "description": "Cloud platform to find the owning team for"},
            },
        },
    },
    {
        "name": "lookup_account_owner",
        "description": "Find who owns a specific cloud account, tenant, or project.",
        "input_schema": {
            "type": "object",
            "properties": {
                "platform": {"type": "string", "description": "Cloud platform (aws, azure, gcp, salesforce)"},
                "account_identifier": {"type": "string", "description": "Account ID, tenant ID, or project ID"},
            },
            "required": ["platform", "account_identifier"],
        },
    },
]

SHADOW_AI_TOOLS = [
    {
        "name": "check_agent_inventory",
        "description": "Check the official agent inventory to see if this agent is already registered and known.",
        "input_schema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "The agent ID to check"},
                "agent_name": {"type": "string", "description": "The agent name to search for"},
                "platform": {"type": "string", "description": "The platform to check"},
            },
            "required": ["agent_id"],
        },
    },
    {
        "name": "check_deployment_records",
        "description": "Check if this agent was deployed through an approved change management process.",
        "input_schema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "The agent ID to check"},
                "raw_metadata": {"type": "object", "description": "The agent's raw metadata for cross-referencing"},
            },
            "required": ["agent_id"],
        },
    },
]

# ---------------------------------------------------------------------------
# Graph 2: Access Review Action Tools
# ---------------------------------------------------------------------------

PERMISSION_REVIEW_TOOLS = [
    {
        "name": "get_agent_permissions",
        "description": "Get the full list of permissions and entitlements for a registered agent.",
        "input_schema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "The agent ID to look up"},
            },
            "required": ["agent_id"],
        },
    },
    {
        "name": "get_required_permissions",
        "description": "Determine the minimum permissions an agent needs based on its type and function.",
        "input_schema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "The agent ID"},
                "agent_type": {"type": "string", "description": "The agent's classified type"},
                "description": {"type": "string", "description": "What the agent does"},
            },
            "required": ["agent_id"],
        },
    },
]

POLICY_REVIEW_TOOLS = [
    {
        "name": "get_security_policies",
        "description": "Retrieve the security policies and access rules that apply to a given agent.",
        "input_schema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "The agent ID to check policies for"},
                "data_sensitivity": {"type": "string", "description": "The agent's data sensitivity level"},
            },
            "required": ["agent_id"],
        },
    },
    {
        "name": "check_policy_compliance",
        "description": "Check an agent's current configuration against a specific policy rule.",
        "input_schema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "The agent ID"},
                "policy_rule": {"type": "string", "description": "The specific policy rule to check against"},
                "agent_permissions": {"type": "array", "items": {"type": "string"}, "description": "The agent's current permissions"},
            },
            "required": ["agent_id", "policy_rule"],
        },
    },
]

INDIRECT_ACCESS_TOOLS = [
    {
        "name": "get_agent_invokers",
        "description": "Get the list of humans/roles that can invoke or interact with this agent.",
        "input_schema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "The agent ID"},
            },
            "required": ["agent_id"],
        },
    },
    {
        "name": "get_invoker_permissions",
        "description": "Get the direct permissions of a human identity to compare against what they gain through the agent.",
        "input_schema": {
            "type": "object",
            "properties": {
                "human_identity": {"type": "string", "description": "The human user or role to check"},
            },
            "required": ["human_identity"],
        },
    },
]


# ===========================================================================
# REPORTING TOOLS — how agents communicate structured results back
# ===========================================================================

# ---------------------------------------------------------------------------
# Phase 1: Discovery — Scanner Reporting Tools
# ---------------------------------------------------------------------------

REPORT_DISCOVERED_AGENT_TOOL = {
    "name": "report_discovered_agent",
    "description": "Report an AI agent found during scanning. Called once per agent discovered. Include ALL fields the platform provides — some agents will have full governance data, others will be sparse. Only platform, discovered_by, and raw_metadata are required.",
    "input_schema": {
        "type": "object",
        "properties": {
            "platform": {"type": "string", "description": "Cloud platform (aws, azure, gcp, salesforce)"},
            "discovered_by": {"type": "string", "description": "Which scanner found this agent"},
            "raw_metadata": {"type": "object", "description": "Platform-specific metadata — whatever the scanner could pull"},
            "agent_name": {"type": "string", "description": "Human-readable name (if available)"},
            "description": {"type": "string", "description": "What the agent does (if available)"},
            "permissions": {"type": "array", "items": {"type": "string"}, "description": "Access permissions (if available)"},
            "data_access": {"type": "array", "items": {"type": "string"}, "description": "Data sources it can reach (if available)"},
            "invokers": {"type": "array", "items": {"type": "string"}, "description": "Who can call this agent (if available)"},
            "agent_type": {"type": "string", "enum": ["autonomous", "copilot", "workflow", "script", "undetermined"], "description": "Agent type if the platform classifies it"},
            "data_sensitivity": {"type": "string", "enum": ["public", "internal", "confidential", "restricted"], "description": "Data sensitivity if known from platform"},
            "risk_score": {"type": "string", "enum": ["low", "medium", "high", "critical"], "description": "Risk score if assessable from platform data"},
            "shadow_ai": {"type": "boolean", "description": "Whether this is shadow AI — true if unregistered/unmonitored"},
            "owner": {"type": "string", "description": "Human owner if tagged in the platform"},
            "backup_owner": {"type": "string", "description": "Backup owner if tagged"},
            "department": {"type": "string", "description": "Owning department if tagged"},
            "ownership_confidence": {"type": "string", "enum": ["high", "low", "unassignable"], "description": "Confidence in ownership assignment"},
        },
        "required": ["platform", "discovered_by", "raw_metadata"],
    },
}

FLAG_SUSPICIOUS_ACTIVITY_TOOL = {
    "name": "flag_suspicious_activity",
    "description": "Flag something that looks like it could be an AI agent but isn't confirmed. Cast a wide net — better to flag and investigate than miss shadow AI.",
    "input_schema": {
        "type": "object",
        "properties": {
            "platform": {"type": "string", "description": "Cloud platform where activity was found"},
            "discovered_by": {"type": "string", "description": "Which scanner flagged this"},
            "resource_identifier": {"type": "string", "description": "ARN, resource ID, or other identifier"},
            "suspicion_reason": {"type": "string", "description": "Why this looks suspicious"},
            "raw_metadata": {"type": "object", "description": "Whatever metadata was available"},
        },
        "required": ["platform", "discovered_by", "resource_identifier", "suspicion_reason", "raw_metadata"],
    },
}

# ---------------------------------------------------------------------------
# Phase 3: Enrichment — Specialist Reporting Tools
# ---------------------------------------------------------------------------

CLASSIFY_AGENT_TOOL = {
    "name": "classify_agent",
    "description": "Classify a registered agent's type, data sensitivity, and risk score. Also generates agent_name and description if missing.",
    "input_schema": {
        "type": "object",
        "properties": {
            "agent_id": {"type": "string", "description": "The registered agent ID"},
            "agent_type": {"type": "string", "enum": ["autonomous", "copilot", "workflow", "script", "undetermined"], "description": "Agent type classification"},
            "data_sensitivity": {"type": "string", "enum": ["public", "internal", "confidential", "restricted"], "description": "Data sensitivity level"},
            "risk_score": {"type": "string", "enum": ["low", "medium", "high", "critical"], "description": "Risk score"},
            "reasoning": {"type": "string", "description": "Why this classification was chosen"},
            "agent_name": {"type": "string", "description": "Generated name if the agent didn't have one"},
            "description": {"type": "string", "description": "Generated description if the agent didn't have one"},
        },
        "required": ["agent_id", "agent_type", "data_sensitivity", "risk_score", "reasoning"],
    },
}

ASSIGN_OWNER_TOOL = {
    "name": "assign_owner",
    "description": "Assign human ownership to a registered agent. Uses team directory and agent metadata to determine the most appropriate owner.",
    "input_schema": {
        "type": "object",
        "properties": {
            "agent_id": {"type": "string", "description": "The registered agent ID"},
            "owner": {"type": "string", "description": "Primary human owner"},
            "backup_owner": {"type": "string", "description": "Backup owner for succession planning"},
            "department": {"type": "string", "description": "Owning department"},
            "ownership_confidence": {"type": "string", "enum": ["high", "low", "unassignable"], "description": "Confidence in the assignment"},
            "rationale": {"type": "string", "description": "Why this owner was chosen"},
        },
        "required": ["agent_id", "owner", "backup_owner", "department", "ownership_confidence", "rationale"],
    },
}

ASSESS_SHADOW_AI_TOOL = {
    "name": "assess_shadow_ai",
    "description": "Determine whether a registered agent is shadow AI — unregistered, unmonitored, deployed outside approved processes.",
    "input_schema": {
        "type": "object",
        "properties": {
            "agent_id": {"type": "string", "description": "The registered agent ID"},
            "shadow_ai": {"type": "boolean", "description": "True if this agent is shadow AI"},
            "reasoning": {"type": "string", "description": "Why this determination was made"},
            "risk_factors": {"type": "array", "items": {"type": "string"}, "description": "Specific risk factors identified"},
        },
        "required": ["agent_id", "shadow_ai", "reasoning", "risk_factors"],
    },
}

# ---------------------------------------------------------------------------
# Graph 2: Access Review — Reviewer Reporting Tools
# ---------------------------------------------------------------------------

FLAG_EXCESSIVE_PERMISSIONS_TOOL = {
    "name": "flag_excessive_permissions",
    "description": "Flag an agent that has permissions beyond what it needs. Example: HR bot with write access to financial databases.",
    "input_schema": {
        "type": "object",
        "properties": {
            "agent_id": {"type": "string", "description": "The agent ID"},
            "excessive_permissions": {"type": "array", "items": {"type": "string"}, "description": "Permissions that are excessive"},
            "details": {"type": "string", "description": "Explanation of why these are excessive"},
            "recommendation": {"type": "string", "enum": ["revoke", "downgrade", "flag_for_review"], "description": "Recommended action"},
            "severity": {"type": "string", "enum": ["critical", "high", "medium", "low"], "description": "Severity level"},
        },
        "required": ["agent_id", "excessive_permissions", "details", "recommendation", "severity"],
    },
}

FLAG_POLICY_VIOLATION_TOOL = {
    "name": "flag_policy_violation",
    "description": "Flag an agent that violates a specific security policy rule.",
    "input_schema": {
        "type": "object",
        "properties": {
            "agent_id": {"type": "string", "description": "The agent ID"},
            "policy_violated": {"type": "string", "description": "Which policy rule is violated"},
            "affected_permissions": {"type": "array", "items": {"type": "string"}, "description": "Permissions involved in the violation"},
            "details": {"type": "string", "description": "Explanation of the violation"},
            "recommendation": {"type": "string", "enum": ["revoke", "downgrade", "flag_for_review"], "description": "Recommended action"},
            "severity": {"type": "string", "enum": ["critical", "high", "medium", "low"], "description": "Severity level"},
        },
        "required": ["agent_id", "policy_violated", "affected_permissions", "details", "recommendation", "severity"],
    },
}

REPORT_INDIRECT_ACCESS_TOOL = {
    "name": "report_indirect_access",
    "description": "Report when a human gains access through an AI agent. The hidden risk — human's own permissions look clean but they can use an agent with elevated access.",
    "input_schema": {
        "type": "object",
        "properties": {
            "agent_id": {"type": "string", "description": "The agent ID"},
            "human_identity": {"type": "string", "description": "The human gaining indirect access"},
            "gained_permissions": {"type": "array", "items": {"type": "string"}, "description": "What permissions the human gains through the agent"},
            "risk_assessment": {"type": "string", "description": "Assessment of the risk this creates"},
            "details": {"type": "string", "description": "Full explanation of the indirect access path"},
            "severity": {"type": "string", "enum": ["critical", "high", "medium", "low"], "description": "Severity level"},
        },
        "required": ["agent_id", "human_identity", "gained_permissions", "risk_assessment", "details", "severity"],
    },
}

APPROVE_AGENT_ACCESS_TOOL = {
    "name": "approve_agent_access",
    "description": "Approve an agent's current access as appropriate after review.",
    "input_schema": {
        "type": "object",
        "properties": {
            "agent_id": {"type": "string", "description": "The agent ID"},
            "rationale": {"type": "string", "description": "Why the access is justified"},
        },
        "required": ["agent_id", "rationale"],
    },
}


# ===========================================================================
# TOOL GROUPS — orchestrator picks from these when building AgentSpecs
# ===========================================================================

# Scanner tool sets (action + reporting)
SCANNER_TOOL_SETS = {
    "aws": AWS_SCANNER_TOOLS + [REPORT_DISCOVERED_AGENT_TOOL, FLAG_SUSPICIOUS_ACTIVITY_TOOL],
    "azure": AZURE_SCANNER_TOOLS + [REPORT_DISCOVERED_AGENT_TOOL, FLAG_SUSPICIOUS_ACTIVITY_TOOL],
    "gcp": GCP_SCANNER_TOOLS + [REPORT_DISCOVERED_AGENT_TOOL, FLAG_SUSPICIOUS_ACTIVITY_TOOL],
    "salesforce": SALESFORCE_SCANNER_TOOLS + [REPORT_DISCOVERED_AGENT_TOOL, FLAG_SUSPICIOUS_ACTIVITY_TOOL],
    "mcp_connector": MCP_CONNECTOR_TOOLS + [REPORT_DISCOVERED_AGENT_TOOL, FLAG_SUSPICIOUS_ACTIVITY_TOOL],
}

# Enrichment tool sets (action + reporting)
ENRICHMENT_TOOL_SETS = {
    "classifier": CLASSIFIER_TOOLS + [CLASSIFY_AGENT_TOOL],
    "ownership": OWNERSHIP_TOOLS + [ASSIGN_OWNER_TOOL],
    "shadow_ai": SHADOW_AI_TOOLS + [ASSESS_SHADOW_AI_TOOL],
}

# Access review tool sets (action + reporting)
REVIEW_TOOL_SETS = {
    "permission_reviewer": PERMISSION_REVIEW_TOOLS + [FLAG_EXCESSIVE_PERMISSIONS_TOOL, APPROVE_AGENT_ACCESS_TOOL],
    "policy_checker": POLICY_REVIEW_TOOLS + [FLAG_POLICY_VIOLATION_TOOL, APPROVE_AGENT_ACCESS_TOOL],
    "indirect_access": INDIRECT_ACCESS_TOOLS + [REPORT_INDIRECT_ACCESS_TOOL],
}

# All tools flattened — for building TOOL_REGISTRY in orchestrator nodes
ALL_SCANNER_TOOLS = AWS_SCANNER_TOOLS + AZURE_SCANNER_TOOLS + GCP_SCANNER_TOOLS + SALESFORCE_SCANNER_TOOLS + MCP_CONNECTOR_TOOLS
ALL_ENRICHMENT_TOOLS = CLASSIFIER_TOOLS + OWNERSHIP_TOOLS + SHADOW_AI_TOOLS
ALL_REVIEW_TOOLS = PERMISSION_REVIEW_TOOLS + POLICY_REVIEW_TOOLS + INDIRECT_ACCESS_TOOLS

ALL_ACTION_TOOLS = ALL_SCANNER_TOOLS + ALL_ENRICHMENT_TOOLS + ALL_REVIEW_TOOLS

ALL_REPORTING_TOOLS = [
    REPORT_DISCOVERED_AGENT_TOOL,
    FLAG_SUSPICIOUS_ACTIVITY_TOOL,
    CLASSIFY_AGENT_TOOL,
    ASSIGN_OWNER_TOOL,
    ASSESS_SHADOW_AI_TOOL,
    FLAG_EXCESSIVE_PERMISSIONS_TOOL,
    FLAG_POLICY_VIOLATION_TOOL,
    REPORT_INDIRECT_ACCESS_TOOL,
    APPROVE_AGENT_ACCESS_TOOL,
]

ALL_TOOLS = ALL_ACTION_TOOLS + ALL_REPORTING_TOOLS

# Name-to-definition lookup — used by execute_agent nodes
TOOL_REGISTRY = {t["name"]: t for t in ALL_TOOLS}
