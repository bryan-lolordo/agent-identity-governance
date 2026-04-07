"""
Review orchestrator, routing, and execution.

1. review_orchestrator (node) — analyzes registry + policies, generates reviewer AgentSpecs
2. route_to_reviewers (routing function) — returns Send objects for parallel fan-out
3. execute_reviewer (node) — runs reviewer LLM in tool-call loop, extracts findings

Same pattern as discovery/enrichment phases.
"""
import os
import json
import logging
from anthropic import Anthropic, APIError, APITimeoutError, APIConnectionError, RateLimitError
from langgraph.types import Send
from state import AccessReviewState, AgentSpec, ReviewFinding
from prompts import REVIEW_ORCHESTRATOR_SYSTEM_PROMPT, REVIEW_ORCHESTRATOR_BACKGROUND
from tools import REVIEW_TOOL_SETS, TOOL_REGISTRY
from data_sources.review import GET_AGENT_INVOKERS, GET_INVOKER_PERMISSIONS

logger = logging.getLogger(__name__)
client = Anthropic()
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-20250514")

# reporting tool names — we extract structured data from these
REPORTING_TOOLS = {
    "flag_excessive_permissions",
    "flag_policy_violation",
    "report_indirect_access",
    "approve_agent_access",
}

# map action tool names to data sources
TOOL_DATA_SOURCES = {
    "get_agent_permissions": None,  # handled dynamically from registry
    "get_required_permissions": None,  # handled dynamically from registry
    "get_security_policies": None,  # handled dynamically from state
    "check_policy_compliance": None,  # LLM reasoning, no external data needed
    "get_agent_invokers": GET_AGENT_INVOKERS,
    "get_invoker_permissions": GET_INVOKER_PERMISSIONS,
}


def _resolve_tool_call(tool_name: str, tool_input: dict, registry_lookup: dict, policies: str) -> str:
    """Resolve an access review action tool call to its data source."""
    if tool_name == "get_agent_permissions":
        agent_id = tool_input.get("agent_id", "")
        agent = registry_lookup.get(agent_id, {})
        return json.dumps({
            "agent_id": agent_id,
            "permissions": agent.get("permissions"),
            "data_access": agent.get("data_access"),
            "raw_metadata": agent.get("raw_metadata", {}),
        }, indent=2, default=str)

    if tool_name == "get_required_permissions":
        agent_id = tool_input.get("agent_id", "")
        agent = registry_lookup.get(agent_id, {})
        return json.dumps({
            "agent_id": agent_id,
            "agent_type": agent.get("agent_type"),
            "description": agent.get("description"),
            "note": "Determine minimum required permissions based on agent function.",
        }, indent=2, default=str)

    if tool_name == "get_security_policies":
        return policies

    if tool_name == "check_policy_compliance":
        return json.dumps({
            "note": "Use the security policies and agent metadata to evaluate compliance.",
        })

    if tool_name == "get_agent_invokers":
        agent_id = tool_input.get("agent_id", "")
        agent = registry_lookup.get(agent_id, {})
        agent_name = agent.get("agent_name", "")
        invoker_data = GET_AGENT_INVOKERS.get(agent_name, {"invokers": []})
        return json.dumps(invoker_data, indent=2)

    if tool_name == "get_invoker_permissions":
        identity = tool_input.get("human_identity", "")
        perms = GET_INVOKER_PERMISSIONS.get(identity, {
            "direct_permissions": [],
            "does_not_have": [],
            "note": f"No permission data found for '{identity}'",
        })
        return json.dumps(perms, indent=2)

    return json.dumps({"error": f"Unknown tool: {tool_name}"})


def review_orchestrator(state: AccessReviewState) -> dict:
    """LLM analyzes registry + policies and decides which review specialists to spawn."""
    registry = state.get("registry", [])
    policies = state.get("security_policies", "")

    # build registry summary for the orchestrator
    registry_summary = json.dumps(registry, indent=2, default=str)

    # build available tools description
    all_review_tools = []
    for tool_set in REVIEW_TOOL_SETS.values():
        all_review_tools.extend(tool_set)
    available_tools_desc = "\n".join(
        f"- {t['name']}: {t['description']}" for t in all_review_tools
    )

    user_message = f"""Analyze the following agent registry and decide which access review specialists to spawn.

Security policies:
{policies}

Agent registry ({len(registry)} agents):
{registry_summary}

Available review tools you can assign:
{available_tools_desc}"""

    logger.info("Review orchestrator: analyzing %d agents", len(registry))

    try:
        response = client.messages.create(
            model=LLM_MODEL,
            max_tokens=4000,
            system=[
                {
                    "type": "text",
                    "text": REVIEW_ORCHESTRATOR_SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                },
                {
                    "type": "text",
                    "text": REVIEW_ORCHESTRATOR_BACKGROUND,
                    "cache_control": {"type": "ephemeral"},
                },
            ],
            messages=[{"role": "user", "content": user_message}],
        )
    except (RateLimitError, APITimeoutError, APIConnectionError) as e:
        logger.error("Review orchestrator transient error: %s", e)
        raise  # let RetryPolicy handle
    except APIError as e:
        logger.error("Review orchestrator API call failed: %s", e)
        return {"review_plan": [], "review_reasoning": f"API error: {e}"}

    # parse the LLM's review plan
    raw = next(
        (block.text for block in response.content if hasattr(block, "text")), "{}"
    )
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
    if raw.endswith("```"):
        raw = raw[:-3]
    raw = raw.strip()

    try:
        plan = json.loads(raw)
    except json.JSONDecodeError:
        logger.error("Failed to parse review plan JSON: %s", raw[:200])
        return {"review_plan": [], "review_reasoning": f"JSON parse error: {raw[:100]}"}

    # convert to AgentSpec list
    agent_specs = []
    for agent_raw in plan.get("agents", []):
        tool_names = agent_raw.get("tool_names", [])
        tools = [TOOL_REGISTRY[name] for name in tool_names if name in TOOL_REGISTRY]

        spec: AgentSpec = {
            "name": agent_raw["name"],
            "role": agent_raw.get("role", ""),
            "system_prompt": agent_raw.get("system_prompt", ""),
            "tools": [t["name"] for t in tools],
            "agent_ids": agent_raw.get("agent_ids", []),
            "context": agent_raw.get("context", None),
        }
        agent_specs.append(spec)

    reasoning = plan.get("reasoning", "")
    logger.info(
        "Review orchestrator planned %d reviewers: %s",
        len(agent_specs),
        [s["name"] for s in agent_specs],
    )

    return {
        "review_plan": agent_specs,
        "review_reasoning": reasoning,
    }


def route_to_reviewers(state: AccessReviewState) -> list[Send]:
    """Routing function — returns Send objects for parallel review fan-out."""
    review_specs = state.get("review_plan") or []
    registry = state.get("registry", [])
    policies = state.get("security_policies", "")

    registry_lookup = {agent["agent_id"]: agent for agent in registry}

    sends = []
    for i, spec in enumerate(review_specs):
        sends.append(Send("execute_reviewer", {
            "agent_spec": spec,
            "registry_lookup": registry_lookup,
            "security_policies": policies,
            "stagger_delay": i * 30,
        }))
    return sends


def execute_reviewer(state: dict) -> dict:
    """Execute an access reviewer — receives isolated state from Send payload.

    Runs a tool-call loop:
    - Action tools (get_agent_permissions, etc.) → return data
    - Reporting tools (flag_excessive_permissions, etc.) → extract findings
    """
    import time

    agent: AgentSpec = state.get("agent_spec")
    if not agent:
        logger.error("No agent_spec in Send payload")
        return {"review_findings": []}

    # stagger parallel reviewers to avoid rate limits on lower API tiers
    stagger = state.get("stagger_delay", 0)
    if stagger > 0:
        logger.info("Reviewer '%s' waiting %ds to stagger API calls", agent.get("name", "?"), stagger)
        time.sleep(stagger)

    registry_lookup = state.get("registry_lookup", {})
    policies = state.get("security_policies", "")

    # build slim context — reviewers need permissions and access, not full raw_metadata
    assigned_agents = []
    for agent_id in agent.get("agent_ids", []):
        if agent_id in registry_lookup:
            full_agent = registry_lookup[agent_id]
            slim_agent = {
                "agent_id": full_agent.get("agent_id"),
                "platform": full_agent.get("platform"),
                "agent_name": full_agent.get("agent_name"),
                "description": full_agent.get("description"),
                "permissions": full_agent.get("permissions"),
                "data_access": full_agent.get("data_access"),
                "invokers": full_agent.get("invokers"),
                "agent_type": full_agent.get("agent_type"),
                "data_sensitivity": full_agent.get("data_sensitivity"),
                "risk_score": full_agent.get("risk_score"),
                "shadow_ai": full_agent.get("shadow_ai"),
                "owner": full_agent.get("owner"),
                "department": full_agent.get("department"),
                "access_mode": full_agent.get("access_mode"),
                "lifecycle_stage": full_agent.get("lifecycle_stage"),
                "credential_type": full_agent.get("credential_type"),
                "credential_expires": full_agent.get("credential_expires"),
            }
            assigned_agents.append(slim_agent)

    agents_context = json.dumps(assigned_agents, indent=2, default=str)

    user_message = f"""Review the following agents' access against security policies.

Security policies:
{policies}

Agents to review:
{agents_context}

Call the appropriate reporting tool for each finding. Check EVERY agent in your batch."""

    logger.info(
        "Executing reviewer '%s' for %d agents",
        agent["name"],
        len(assigned_agents),
    )

    tools = [TOOL_REGISTRY[name] for name in agent["tools"] if name in TOOL_REGISTRY]
    messages = [{"role": "user", "content": user_message}]
    review_findings = []
    max_turns = 15  # reviews may need more turns than discovery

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
            logger.error("Reviewer '%s' transient error (turn %d): %s", agent["name"], turn, e)
            raise  # let RetryPolicy handle
        except (RateLimitError, APIError) as e:
            logger.error("Reviewer '%s' API error (turn %d): %s", agent["name"], turn, e)
            break

        tool_calls = [block for block in response.content if block.type == "tool_use"]

        if response.stop_reason == "end_turn" and not tool_calls:
            logger.info("Reviewer '%s' finished after %d turns", agent["name"], turn + 1)
            break

        if not tool_calls:
            break

        tool_results = []
        for tc in tool_calls:
            inp = tc.input if isinstance(tc.input, dict) else {}

            if tc.name in REPORTING_TOOLS:
                finding: ReviewFinding = {
                    "agent_id": inp.get("agent_id", ""),
                    "finding_type": inp.get("finding_type", tc.name),
                    "details": inp.get("details", inp.get("rationale", "")),
                    "affected_permissions": inp.get("affected_permissions",
                                                     inp.get("excessive_permissions",
                                                              inp.get("gained_permissions", []))),
                    "recommendation": inp.get("recommendation", "flag_for_review"),
                    "severity": inp.get("severity", "medium"),
                    "human_identity": inp.get("human_identity"),
                    "gained_permissions": inp.get("gained_permissions"),
                }

                # handle approve_agent_access specifically
                if tc.name == "approve_agent_access":
                    finding["finding_type"] = "approved"
                    finding["recommendation"] = "approve"
                    finding["severity"] = "low"
                    finding["affected_permissions"] = []

                review_findings.append(finding)
                logger.info(
                    "Reviewer '%s' reported %s for %s",
                    agent["name"],
                    finding["finding_type"],
                    inp.get("agent_id", "?"),
                )

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": json.dumps({"status": "recorded"}),
                })

            else:
                # action tool — resolve to data
                result = _resolve_tool_call(tc.name, inp, registry_lookup, policies)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": result,
                })

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

    logger.info(
        "Reviewer '%s' complete — %d findings",
        agent["name"],
        len(review_findings),
    )

    return {"review_findings": review_findings}
