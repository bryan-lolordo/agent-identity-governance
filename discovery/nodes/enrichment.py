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

    # build a gap summary for the orchestrator — show each agent's missing fields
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
    for i, spec in enumerate(enrichment_specs):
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
            "stagger_delay": i * 30,  # stagger by 30s per specialist to avoid rate limits
        }))

    return sends


def execute_enrichment(state: dict) -> dict:
    """Execute an enrichment specialist — receives isolated state from Send payload.

    Runs a tool-call loop:
    - Action tools (lookup_agent_metadata, etc.) → resolve to data sources
    - Reporting tools (classify_agent, assign_owner, assess_shadow_ai) → extract updates
    """
    import time

    agent: AgentSpec = state.get("agent_spec")
    if not agent:
        logger.error("No agent_spec in Send payload")
        return {"enrichment_updates": []}

    # stagger parallel specialists to avoid rate limits on lower API tiers
    stagger = state.get("stagger_delay", 0)
    if stagger > 0:
        logger.info("Enrichment '%s' waiting %ds to stagger API calls", agent.get("name", "?"), stagger)
        time.sleep(stagger)

    registry_lookup = state.get("registry_lookup", {})
    team_directory = state.get("team_directory", "")

    # build context — include key raw_metadata fields for classification
    # but strip verbose fields (full ARNs, guardrail configs) to keep prompts focused
    assigned_agents = []
    for agent_id in agent.get("agent_ids", []):
        if agent_id in registry_lookup:
            full_agent = registry_lookup[agent_id]
            metadata = full_agent.get("raw_metadata", {})
            if not isinstance(metadata, dict):
                metadata = {}

            key_metadata = {}
            for key in [
                "function_name", "endpoint_name", "workflow_name", "bot_name",
                "resource_type", "runtime", "status", "trigger",
                "environment_variables_flagged", "tags", "labels",
                "created_by", "description", "note",
                "suspicious_flag", "suspicion_reason", "resource_identifier",
                "foundation_model", "ai_model", "einstein_model", "model",
                "interaction_logging", "audit_logging", "data_capture_enabled",
            ]:
                if key in metadata and metadata[key]:
                    key_metadata[key] = metadata[key]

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
                "key_metadata": key_metadata,
            }
            assigned_agents.append(slim_agent)

    agents_context = json.dumps(assigned_agents, indent=2, default=str)

    # only include team directory for specialists that need it (ownership)
    tools_list = agent.get("tools", [])
    needs_directory = "assign_owner" in tools_list or "lookup_team_directory" in tools_list

    directory_section = f"""
Team directory (for ownership assignment):
{team_directory}""" if needs_directory else ""

    user_message = f"""You have been assigned {len(assigned_agents)} agents to process.
You MUST call the reporting tool exactly {len(assigned_agents)} times — once for each agent listed below.
Do not stop until every agent has been processed.

Agents assigned to you ({len(assigned_agents)} total):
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


def critique_enrichments(state: DiscoveryState) -> dict:
    """Reflection step — validates enrichment updates before merging.

    Reviews each update against the agent's raw metadata and flags
    questionable classifications. Same pattern as V2 critique_fix.

    Returns approved_updates (pass through) and rejected_updates (with feedback).
    """
    updates = state.get("enrichment_updates", [])
    registry = state.get("registry", [])
    retry_count = state.get("enrichment_retry_count", 0)

    if not updates:
        logger.info("Critique: no updates to review")
        return {
            "approved_updates": [],
            "rejected_updates": None,
            "enrichment_retry_count": retry_count,
        }

    # build registry lookup for context
    registry_lookup = {a["agent_id"]: a for a in registry}

    # build a slim summary of each update + relevant agent context
    updates_for_review = []
    for update in updates:
        agent_id = update.get("agent_id", "")
        agent = registry_lookup.get(agent_id, {})
        updates_for_review.append({
            "update": update,
            "agent_context": {
                "agent_id": agent_id,
                "platform": agent.get("platform"),
                "agent_name": agent.get("agent_name"),
                "description": agent.get("description"),
                "permissions": agent.get("permissions"),
                "data_access": agent.get("data_access"),
                "raw_metadata_keys": list(agent.get("raw_metadata", {}).keys()),
            },
        })

    review_text = json.dumps(updates_for_review, indent=2, default=str)

    prompt = f"""You are an Enrichment Quality Reviewer. Evaluate whether these enrichment updates are accurate.

For each update, check:
1. Does the agent_type match what the agent actually does? (e.g., a scheduled cron job shouldn't be "autonomous")
2. Does the risk_score match the agent's actual permissions and data access? (e.g., read-only log access shouldn't be "critical")
3. Is the shadow_ai classification correct? (check if it was in the known inventory)
4. Is the ownership assignment reasonable for the platform/function?
5. Does the data_sensitivity match what the agent can actually access?

ENRICHMENT UPDATES TO REVIEW:
{review_text}

Respond with ONLY valid JSON:
{{
    "reviews": [
        {{
            "agent_id": "AIS-XXXXX",
            "approved": true/false,
            "feedback": "explanation if rejected, null if approved"
        }}
    ]
}}"""

    try:
        response = client.messages.create(
            model=LLM_MODEL,
            max_tokens=2000,
            messages=[{"role": "user", "content": prompt}],
        )
    except (RateLimitError, APITimeoutError, APIConnectionError) as e:
        logger.error("Critique transient error: %s", e)
        raise
    except APIError as e:
        logger.error("Critique API call failed: %s — approving all by default", e)
        return {
            "approved_updates": updates,
            "rejected_updates": None,
            "enrichment_retry_count": retry_count,
        }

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
        result = json.loads(raw)
        reviews = result.get("reviews", [])
    except json.JSONDecodeError:
        logger.warning("Critique returned non-JSON, approving all by default")
        return {
            "approved_updates": updates,
            "rejected_updates": None,
            "enrichment_retry_count": retry_count,
        }

    # split into approved and rejected
    review_lookup = {r["agent_id"]: r for r in reviews}
    approved = []
    rejected = []

    for update in updates:
        agent_id = update.get("agent_id", "")
        review = review_lookup.get(agent_id, {"approved": True})

        if review.get("approved", True):
            approved.append(update)
        else:
            rejected.append({
                "update": update,
                "feedback": review.get("feedback", "No feedback provided"),
            })

    logger.info(
        "Critique: %d approved, %d rejected (retry %d)",
        len(approved),
        len(rejected),
        retry_count,
    )
    for r in rejected:
        logger.info(
            "  Rejected %s: %s",
            r["update"].get("agent_id", "?"),
            r["feedback"][:100],
        )

    return {
        "approved_updates": approved,
        "rejected_updates": rejected if rejected else None,
        "enrichment_retry_count": retry_count,
    }


def route_after_critique(state: DiscoveryState):
    """If critique rejected updates and retries remain, re-enrich. Otherwise merge."""
    from langgraph.types import Send

    rejected = state.get("rejected_updates")
    retry_count = state.get("enrichment_retry_count", 0)
    max_retries = 2

    if rejected and retry_count < max_retries:
        # re-enrich only the rejected agents with critique feedback
        registry = state.get("registry", [])
        full_lookup = {a["agent_id"]: a for a in registry}

        # group rejected by the type of update that failed
        rejected_ids = [r["update"].get("agent_id") for r in rejected]
        feedback_by_id = {r["update"]["agent_id"]: r["feedback"] for r in rejected}

        batch_lookup = {aid: full_lookup[aid] for aid in rejected_ids if aid in full_lookup}

        feedback_text = "\n".join(
            f"- {aid}: {fb}" for aid, fb in feedback_by_id.items()
        )

        spec: AgentSpec = {
            "name": f"re_enrichment_retry_{retry_count + 1}",
            "role": "Re-enrich agents that failed critique review",
            "system_prompt": f"""You are re-enriching agents that failed quality review.
Previous enrichment was rejected with this feedback:

{feedback_text}

Address the feedback and provide corrected classifications. Call the appropriate reporting tool for each agent.""",
            "tools": ["classify_agent", "assign_owner", "assess_shadow_ai",
                       "lookup_agent_metadata", "check_data_sources",
                       "lookup_team_directory", "check_agent_inventory"],
            "agent_ids": rejected_ids,
            "context": f"Retry {retry_count + 1} — addressing critique feedback",
        }

        logger.info(
            "Critique routing %d rejected agents for re-enrichment (retry %d)",
            len(rejected_ids),
            retry_count + 1,
        )

        return [Send("execute_enrichment", {
            "agent_spec": spec,
            "registry_lookup": batch_lookup,
            "team_directory": state.get("team_directory", ""),
            "stagger_delay": 0,
            "is_retry": True,
            "retry_count": retry_count + 1,
        })]

    # all approved or max retries reached — proceed to merge
    return "merge_enrichments"


def merge_enrichments(state: DiscoveryState) -> dict:
    """Applies approved enrichment updates to registry by agent ID.

    Uses approved_updates from critique if available, otherwise falls back
    to enrichment_updates (for cases where critique is skipped).
    """
    registry = state.get("registry", [])
    # use approved updates from critique, fall back to all updates if no critique ran
    updates = state.get("approved_updates") or state.get("enrichment_updates", [])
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
