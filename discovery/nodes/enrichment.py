"""
Enrichment orchestrator, routing, execution, and merge.

1. enrichment_orchestrator (node) — analyzes gaps against governance checklist,
   generates specialist AgentSpecs (classifier, ownership, shadow AI)
2. route_to_enrichment (routing function) — returns Send objects for parallel fan-out
3. execute_enrichment (node) — runs specialist LLM in tool-call loop, extracts updates
4. merge_enrichments (node) — applies enrichment_updates to registry by agent ID

Same pattern as discovery phase but updating existing agents instead of finding new ones.
"""
import os
import json
import logging
from anthropic import Anthropic, APIError, APITimeoutError, APIConnectionError, RateLimitError
from langgraph.types import Send
from state import DiscoveryState, AgentSpec, GOVERNANCE_CHECKLIST
from prompts import ENRICHMENT_ORCHESTRATOR_SYSTEM_PROMPT, ENRICHMENT_ORCHESTRATOR_BACKGROUND
from tools import ENRICHMENT_TOOL_SETS, TOOL_REGISTRY
from data_sources.enrichment import (
    CHECK_DATA_SOURCES,
    CHECK_AGENT_INVENTORY,
    CHECK_DEPLOYMENT_RECORDS,
)
from data_sources.environment import TEAM_DIRECTORY

logger = logging.getLogger(__name__)
client = Anthropic()
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-20250514")

# reporting tool names — we extract structured data from these
REPORTING_TOOLS = {"classify_agent", "assign_owner", "assess_shadow_ai"}

# map action tool names to data sources
TOOL_DATA_SOURCES = {
    "lookup_agent_metadata": None,  # handled dynamically from registry
    "check_data_sources": CHECK_DATA_SOURCES,
    "lookup_team_directory": TEAM_DIRECTORY,
    "lookup_account_owner": TEAM_DIRECTORY,  # same source
    "check_agent_inventory": CHECK_AGENT_INVENTORY,
    "check_deployment_records": CHECK_DEPLOYMENT_RECORDS,
}


def _resolve_tool_call(tool_name: str, tool_input: dict, registry_lookup: dict) -> str:
    """Resolve an enrichment action tool call to its data source."""
    # lookup_agent_metadata — return the agent's full data from registry
    if tool_name == "lookup_agent_metadata":
        agent_id = tool_input.get("agent_id", "")
        agent = registry_lookup.get(agent_id)
        if agent:
            return json.dumps(agent, indent=2, default=str)
        return json.dumps({"error": f"Agent '{agent_id}' not found in registry"})

    data = TOOL_DATA_SOURCES.get(tool_name)
    if data is None:
        return json.dumps({"error": f"No data source for tool: {tool_name}"})
    if isinstance(data, str):
        return data
    return json.dumps(data, indent=2)


def enrichment_orchestrator(state: DiscoveryState) -> dict:
    """LLM analyzes registry gaps and decides which enrichment specialists to spawn.

    Returns enrichment_plan (list of AgentSpec) and enrichment_reasoning to state.
    """
    registry = state.get("registry", [])
    team_directory = state.get("team_directory", "")
    checklist = state.get("governance_checklist", GOVERNANCE_CHECKLIST)

    # build a gap summary for the orchestrator
    gap_summary_lines = []
    for agent in registry:
        missing = [field for field in checklist if not agent.get(field)]
        if missing:
            agent_id = agent.get("agent_id", "?")
            agent_name = agent.get("agent_name") or "unnamed"
            platform = agent.get("platform", "?")
            gap_summary_lines.append(
                f"- {agent_id} ({agent_name}, {platform}): missing {', '.join(missing)}"
            )

    if not gap_summary_lines:
        logger.info("Enrichment orchestrator: all agents complete, no enrichment needed")
        return {
            "enrichment_plan": None,
            "enrichment_reasoning": "All agents are complete — no enrichment needed.",
        }

    gap_summary = "\n".join(gap_summary_lines)

    # build available tools description
    all_enrichment_tools = []
    for tool_set in ENRICHMENT_TOOL_SETS.values():
        all_enrichment_tools.extend(tool_set)
    available_tools_desc = "\n".join(
        f"- {t['name']}: {t['description']}" for t in all_enrichment_tools
    )

    user_message = f"""Analyze the following agent registry gaps and decide which enrichment specialists to spawn.

Governance checklist (required fields): {', '.join(checklist)}

Agents with gaps:
{gap_summary}

Team directory:
{team_directory}

Available enrichment tools you can assign:
{available_tools_desc}"""

    logger.info("Enrichment orchestrator: %d agents have gaps", len(gap_summary_lines))

    try:
        response = client.messages.create(
            model=LLM_MODEL,
            max_tokens=4000,
            system=[
                {
                    "type": "text",
                    "text": ENRICHMENT_ORCHESTRATOR_SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                },
                {
                    "type": "text",
                    "text": ENRICHMENT_ORCHESTRATOR_BACKGROUND,
                    "cache_control": {"type": "ephemeral"},
                },
            ],
            messages=[{"role": "user", "content": user_message}],
        )
    except (RateLimitError, APITimeoutError, APIConnectionError) as e:
        logger.error("Enrichment orchestrator transient error: %s", e)
        raise  # let RetryPolicy handle
    except APIError as e:
        logger.error("Enrichment orchestrator API call failed: %s", e)
        return {"enrichment_plan": [], "enrichment_reasoning": f"API error: {e}"}

    # parse the LLM's enrichment plan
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
        logger.error("Failed to parse enrichment plan JSON: %s", raw[:200])
        return {"enrichment_plan": [], "enrichment_reasoning": f"JSON parse error: {raw[:100]}"}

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
        "Enrichment orchestrator planned %d specialists: %s",
        len(agent_specs),
        [s["name"] for s in agent_specs],
    )

    return {
        "enrichment_plan": agent_specs,
        "enrichment_reasoning": reasoning,
    }


def route_to_enrichment(state: DiscoveryState) -> list[Send]:
    """Routing function — returns Send objects for parallel enrichment fan-out."""
    enrichment_specs = state.get("enrichment_plan") or []
    registry = state.get("registry", [])

    # build a lookup so each specialist can access its assigned agents' data
    full_lookup = {agent["agent_id"]: agent for agent in registry}

    sends = []
    for spec in enrichment_specs:
        # only send the agents this specialist needs, not the full registry
        batch_lookup = {
            aid: full_lookup[aid]
            for aid in spec.get("agent_ids", [])
            if aid in full_lookup
        }
        sends.append(Send("execute_enrichment", {
            "agent_spec": spec,
            "registry_lookup": batch_lookup,
            "team_directory": state.get("team_directory", ""),
        }))

    return sends


def execute_enrichment(state: dict) -> dict:
    """Execute an enrichment specialist — receives isolated state from Send payload.

    Runs a tool-call loop:
    - Action tools (lookup_agent_metadata, etc.) → resolve to data sources
    - Reporting tools (classify_agent, assign_owner, assess_shadow_ai) → extract updates
    """
    agent: AgentSpec = state.get("agent_spec")
    if not agent:
        logger.error("No agent_spec in Send payload")
        return {"enrichment_updates": []}

    registry_lookup = state.get("registry_lookup", {})
    team_directory = state.get("team_directory", "")

    # build context about the agents this specialist is working on
    assigned_agents = []
    for agent_id in agent.get("agent_ids", []):
        if agent_id in registry_lookup:
            assigned_agents.append(registry_lookup[agent_id])

    agents_context = json.dumps(assigned_agents, indent=2, default=str)

    # only include team directory for specialists that need it (ownership)
    tools_list = agent.get("tools", [])
    needs_directory = "assign_owner" in tools_list or "lookup_team_directory" in tools_list

    directory_section = f"""
Team directory (for ownership assignment):
{team_directory}""" if needs_directory else ""

    user_message = f"""Process the following agents. Call the appropriate reporting tool once per agent.

Agents assigned to you:
{agents_context}
{directory_section}"""

    logger.info(
        "Executing enrichment specialist '%s' for %d agents",
        agent["name"],
        len(assigned_agents),
    )

    # resolve tool names to full definitions
    tools = [TOOL_REGISTRY[name] for name in agent["tools"] if name in TOOL_REGISTRY]
    messages = [{"role": "user", "content": user_message}]
    enrichment_updates = []
    max_turns = 10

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
            logger.error("Enrichment '%s' transient error (turn %d): %s", agent["name"], turn, e)
            raise  # let RetryPolicy handle
        except (RateLimitError, APIError) as e:
            logger.error("Enrichment '%s' API error (turn %d): %s", agent["name"], turn, e)
            break

        tool_calls = [block for block in response.content if block.type == "tool_use"]

        if response.stop_reason == "end_turn" and not tool_calls:
            logger.info("Enrichment '%s' finished after %d turns", agent["name"], turn + 1)
            break

        if not tool_calls:
            break

        tool_results = []
        for tc in tool_calls:
            inp = tc.input if isinstance(tc.input, dict) else {}

            if tc.name in REPORTING_TOOLS:
                # extract enrichment update keyed by agent_id
                update = {"agent_id": inp.get("agent_id", "")}

                if tc.name == "classify_agent":
                    update["agent_type"] = inp.get("agent_type")
                    update["data_sensitivity"] = inp.get("data_sensitivity")
                    update["risk_score"] = inp.get("risk_score")
                    if inp.get("agent_name"):
                        update["agent_name"] = inp["agent_name"]
                    if inp.get("description"):
                        update["description"] = inp["description"]

                elif tc.name == "assign_owner":
                    update["owner"] = inp.get("owner")
                    update["backup_owner"] = inp.get("backup_owner")
                    update["department"] = inp.get("department")
                    update["ownership_confidence"] = inp.get("ownership_confidence")

                elif tc.name == "assess_shadow_ai":
                    update["shadow_ai"] = inp.get("shadow_ai")

                enrichment_updates.append(update)
                logger.info(
                    "Enrichment '%s' updated %s via %s",
                    agent["name"],
                    inp.get("agent_id", "?"),
                    tc.name,
                )

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": json.dumps({"status": "recorded"}),
                })

            else:
                # action tool — resolve to data source
                result = _resolve_tool_call(tc.name, inp, registry_lookup)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": result,
                })

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

    logger.info(
        "Enrichment '%s' complete — %d updates",
        agent["name"],
        len(enrichment_updates),
    )

    return {"enrichment_updates": enrichment_updates}


def merge_enrichments(state: DiscoveryState) -> dict:
    """Applies enrichment_updates to registry by agent ID.

    Pure Python — no LLM. Loops through the update list and fills in
    the gaps on each registered agent. This is Option A from our design:
    updates are in a list, applied in order, fully auditable.
    """
    registry = state.get("registry", [])
    updates = state.get("enrichment_updates", [])
    checklist = state.get("governance_checklist", GOVERNANCE_CHECKLIST)

    logger.info("Merge: applying %d enrichment updates to %d agents", len(updates), len(registry))

    # build lookup by agent_id
    lookup = {agent["agent_id"]: agent for agent in registry}

    # apply updates
    for update in updates:
        agent_id = update.get("agent_id", "")
        if agent_id not in lookup:
            logger.warning("Merge: update references unknown agent_id '%s', skipping", agent_id)
            continue

        agent = lookup[agent_id]
        for field, value in update.items():
            if field == "agent_id":
                continue
            if value is not None:
                agent[field] = value

    # check for unresolved gaps
    unresolved = []
    for agent in lookup.values():
        missing = [field for field in checklist if not agent.get(field)]
        if missing:
            unresolved.append({
                "agent_id": agent["agent_id"],
                "agent_name": agent.get("agent_name") or "unnamed",
                "missing_fields": missing,
            })

    if unresolved:
        logger.warning("Merge: %d agents still have unresolved gaps", len(unresolved))
    else:
        logger.info("Merge: all agents now meet governance checklist")

    return {
        "registry": list(lookup.values()),
        "unresolved_gaps": unresolved if unresolved else None,
    }
