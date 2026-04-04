"""
Scanner execution node.

execute_scanner receives an isolated Send payload containing an AgentSpec
and environment_config. It runs the scanner LLM in a tool-call loop:

1. LLM calls action tools (scan_bedrock_agents, scan_lambda_functions, etc.)
   → node resolves tool calls to platform data sources
2. LLM analyzes results, calls reporting tools (report_discovered_agent,
   flag_suspicious_activity) → node extracts structured findings
3. Loop continues until LLM stops calling tools (end_turn)

Returns raw_findings to accumulate via operator.add.

Same pattern as V2 execute_agent, but with a tool-call loop for action tools.
"""
import os
import json
import logging
from anthropic import Anthropic, APIError, APITimeoutError, APIConnectionError, RateLimitError
from state import AgentSpec, RawFinding
from tools import TOOL_REGISTRY
from data_sources.scanners import (
    SCAN_BEDROCK_AGENTS,
    SCAN_LAMBDA_FUNCTIONS,
    SCAN_SAGEMAKER_ENDPOINTS,
    SCAN_IAM_FOR_AI_PERMISSIONS,
    SCAN_COPILOT_STUDIO,
    SCAN_AZURE_OPENAI_DEPLOYMENTS,
    SCAN_LOGIC_APPS,
    SCAN_VERTEX_AGENTS,
    SCAN_CLOUD_FUNCTIONS,
    SCAN_EINSTEIN_BOTS,
    SCAN_AGENTFORCE,
    SCAN_SALESFORCE_FLOWS,
)

logger = logging.getLogger(__name__)
client = Anthropic()
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-20250514")

# map action tool names to their data sources
TOOL_DATA_SOURCES = {
    "scan_bedrock_agents": SCAN_BEDROCK_AGENTS,
    "scan_lambda_functions": SCAN_LAMBDA_FUNCTIONS,
    "scan_sagemaker_endpoints": SCAN_SAGEMAKER_ENDPOINTS,
    "scan_iam_for_ai_permissions": SCAN_IAM_FOR_AI_PERMISSIONS,
    "scan_copilot_studio": SCAN_COPILOT_STUDIO,
    "scan_azure_openai_deployments": SCAN_AZURE_OPENAI_DEPLOYMENTS,
    "scan_logic_apps": SCAN_LOGIC_APPS,
    "scan_vertex_agents": SCAN_VERTEX_AGENTS,
    "scan_cloud_functions": SCAN_CLOUD_FUNCTIONS,
    "scan_einstein_bots": SCAN_EINSTEIN_BOTS,
    "scan_agentforce": SCAN_AGENTFORCE,
    "scan_salesforce_flows": SCAN_SALESFORCE_FLOWS,
}

# reporting tool names — we extract structured data from these
REPORTING_TOOLS = {"report_discovered_agent", "flag_suspicious_activity"}


def _resolve_tool_call(tool_name: str) -> str:
    """Resolve an action tool call to its data source and return as JSON string."""
    # live MCP connector — fetches agents from external MCP server
    if tool_name == "scan_mcp_connector":
        from data_sources.mcp_connector import get_mcp_agents
        data = get_mcp_agents()
        return json.dumps(data, indent=2, default=str)

    data = TOOL_DATA_SOURCES.get(tool_name)
    if data is None:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})

    # data is keyed by account/tenant/project/org ID — flatten all results
    if isinstance(data, dict):
        all_results = []
        for value in data.values():
            if isinstance(value, list):
                all_results.extend(value)
            else:
                all_results.append(value)
        return json.dumps(all_results, indent=2)

    return json.dumps(data, indent=2)


def execute_scanner(state: dict) -> dict:
    """Execute a platform scanner — receives isolated state from Send payload.

    Send payload contains:
        - agent_spec: AgentSpec with name, system_prompt, tools, context
        - environment_config: the target environment description

    Runs a tool-call loop:
    - Action tool calls → resolve to platform data
    - Reporting tool calls → extract structured findings
    - Loop until LLM sends end_turn
    """
    agent: AgentSpec = state.get("agent_spec")
    if not agent:
        logger.error("No agent_spec in Send payload")
        return {"raw_findings": []}

    environment_config = state.get("environment_config", "")

    user_message = f"""Scan the following environment and report all AI agents you discover.

{environment_config}

Use your scanning tools to discover agents on your assigned platform. For each confirmed agent,
call `report_discovered_agent` with all available metadata. For anything suspicious but
unconfirmed, call `flag_suspicious_activity`. Report EVERYTHING — cast a wide net."""

    logger.info("Executing scanner '%s' with tools: %s", agent["name"], agent["tools"])

    # resolve tool names to full definitions
    tools = [TOOL_REGISTRY[name] for name in agent["tools"] if name in TOOL_REGISTRY]

    # build messages for the conversation loop
    messages = [{"role": "user", "content": user_message}]
    raw_findings = []
    suspicious_flags = []
    max_turns = 10  # safety limit

    for turn in range(max_turns):
        try:
            response = client.messages.create(
                model=LLM_MODEL,
                max_tokens=4000,
                system=[
                    {
                        "type": "text",
                        "text": agent["system_prompt"],
                        "cache_control": {"type": "ephemeral"},
                    },
                ],
                tools=tools,
                messages=messages,
            )
        except (APITimeoutError, APIConnectionError) as e:
            logger.error("Scanner '%s' transient error (turn %d): %s", agent["name"], turn, e)
            raise  # let RetryPolicy handle
        except (RateLimitError, APIError) as e:
            logger.error("Scanner '%s' API error (turn %d): %s", agent["name"], turn, e)
            break

        # check if LLM is done (end_turn with no tool calls)
        tool_calls = [block for block in response.content if block.type == "tool_use"]

        if response.stop_reason == "end_turn" and not tool_calls:
            logger.info("Scanner '%s' finished after %d turns", agent["name"], turn + 1)
            break

        if not tool_calls:
            break

        # process each tool call
        tool_results = []
        for tc in tool_calls:
            inp = tc.input if isinstance(tc.input, dict) else {}

            if tc.name in REPORTING_TOOLS:
                # extract structured data from reporting tool calls
                if tc.name == "report_discovered_agent":
                    # validate raw_metadata is a dict
                    raw_meta = inp.get("raw_metadata", {})
                    if isinstance(raw_meta, str):
                        try:
                            raw_meta = json.loads(raw_meta)
                        except (json.JSONDecodeError, TypeError):
                            raw_meta = {"raw_content": raw_meta}
                    if not isinstance(raw_meta, dict):
                        raw_meta = {"raw_content": str(raw_meta)}

                    finding: RawFinding = {
                        "platform": inp.get("platform", ""),
                        "discovered_by": agent["name"],
                        "raw_metadata": raw_meta,
                        "agent_name": inp.get("agent_name"),
                        "description": inp.get("description"),
                        "permissions": inp.get("permissions"),
                        "data_access": inp.get("data_access"),
                        "invokers": inp.get("invokers"),
                        "agent_type": inp.get("agent_type"),
                        "data_sensitivity": inp.get("data_sensitivity"),
                        "risk_score": inp.get("risk_score"),
                        "shadow_ai": inp.get("shadow_ai"),
                        "owner": inp.get("owner"),
                        "backup_owner": inp.get("backup_owner"),
                        "department": inp.get("department"),
                        "ownership_confidence": inp.get("ownership_confidence"),
                    }
                    raw_findings.append(finding)
                    logger.info(
                        "Scanner '%s' reported agent: %s (%s)",
                        agent["name"],
                        inp.get("agent_name", "unnamed"),
                        inp.get("platform", "?"),
                    )

                elif tc.name == "flag_suspicious_activity":
                    flag_meta = inp.get("raw_metadata", {})
                    if isinstance(flag_meta, str):
                        try:
                            flag_meta = json.loads(flag_meta)
                        except (json.JSONDecodeError, TypeError):
                            flag_meta = {"raw_content": flag_meta}
                    if not isinstance(flag_meta, dict):
                        flag_meta = {"raw_content": str(flag_meta)}

                    suspicious_flags.append({
                        "platform": inp.get("platform", ""),
                        "discovered_by": agent["name"],
                        "resource_identifier": inp.get("resource_identifier", ""),
                        "suspicion_reason": inp.get("suspicion_reason", ""),
                        "raw_metadata": flag_meta,
                    })
                    logger.info(
                        "Scanner '%s' flagged suspicious: %s",
                        agent["name"],
                        inp.get("resource_identifier", "?"),
                    )

                # return confirmation to LLM
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": json.dumps({"status": "recorded"}),
                })

            else:
                # action tool — resolve to platform data
                result = _resolve_tool_call(tc.name)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": result,
                })
                logger.info(
                    "Scanner '%s' called action tool '%s'",
                    agent["name"],
                    tc.name,
                )

        # append assistant response + tool results for next turn
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

    # convert suspicious flags to raw findings as well (they enter the pipeline too)
    for flag in suspicious_flags:
        raw_findings.append({
            "platform": flag["platform"],
            "discovered_by": flag["discovered_by"],
            "raw_metadata": {
                **flag["raw_metadata"],
                "suspicious_flag": True,
                "resource_identifier": flag["resource_identifier"],
                "suspicion_reason": flag["suspicion_reason"],
            },
            "agent_name": None,
            "description": None,
            "permissions": None,
            "data_access": None,
            "invokers": None,
        })

    logger.info(
        "Scanner '%s' complete — %d agents found, %d suspicious flags",
        agent["name"],
        len(raw_findings) - len(suspicious_flags),
        len(suspicious_flags),
    )

    return {"raw_findings": raw_findings}
