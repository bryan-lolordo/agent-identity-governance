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
from config.environment import TEAM_DIRECTORY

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


SENSITIVE_DATA_KEYWORDS = {
    "pii", "financial", "payment", "billing", "salary", "ssn", "credit",
    "transaction", "customer_accounts", "employee", "hipaa", "restricted",
}

WRITE_PERMISSION_KEYWORDS = {
    "putobject", "putitem", "write", "delete", "create", "update", "insert",
    "admin", "full_control", "fullcontrol",
}


def _deterministic_sanity_checks(registry: list) -> dict:
    """Pure Python — flags pre-filled fields that look wrong based on the agent's own data.

    Returns a dict of agent_id -> list of issues. Each issue names the suspect field
    and a reason, so the enrichment specialist gets context on what to re-evaluate.
    """
    flagged = {}

    for agent in registry:
        agent_id = agent.get("agent_id", "?")
        issues = []

        data_access = agent.get("data_access") or []
        permissions = agent.get("permissions") or []
        raw_metadata = agent.get("raw_metadata") or {}
        data_access_lower = " ".join(str(d).lower() for d in data_access)
        permissions_lower = " ".join(str(p).lower() for p in permissions)
        metadata_str = str(raw_metadata).lower()

        touches_sensitive_data = any(kw in data_access_lower for kw in SENSITIVE_DATA_KEYWORDS)
        has_write_permissions = any(kw in permissions_lower for kw in WRITE_PERMISSION_KEYWORDS)

        # Rule 1: data_sensitivity too low for the data it accesses
        data_sensitivity = agent.get("data_sensitivity")
        if data_sensitivity in ("public", "internal") and touches_sensitive_data:
            issues.append({
                "field": "data_sensitivity",
                "value": data_sensitivity,
                "reason": f"Classified as '{data_sensitivity}' but data_access contains sensitive resources: {data_access}",
            })

        # Rule 2: risk_score too low given permissions + data sensitivity
        risk_score = agent.get("risk_score")
        if risk_score == "low" and (touches_sensitive_data or has_write_permissions):
            issues.append({
                "field": "risk_score",
                "value": risk_score,
                "reason": f"Classified as 'low' risk but has {'sensitive data access' if touches_sensitive_data else 'write permissions'}: permissions={permissions}",
            })

        if risk_score in ("low", "medium") and data_sensitivity in ("restricted", "confidential") and has_write_permissions:
            issues.append({
                "field": "risk_score",
                "value": risk_score,
                "reason": f"Classified as '{risk_score}' but has write permissions to {data_sensitivity} data",
            })

        # Rule 3: shadow_ai marked False but has personal API keys in metadata
        shadow_ai = agent.get("shadow_ai")
        personal_key_indicators = {"openai_api_key", "anthropic_api_key", "personal_token", "huggingface_token"}
        env_vars = raw_metadata.get("environment_variables_flagged", [])
        env_vars_lower = [str(v).lower() for v in env_vars]
        has_personal_keys = any(kw in metadata_str or kw in " ".join(env_vars_lower) for kw in personal_key_indicators)

        if shadow_ai is False and has_personal_keys:
            issues.append({
                "field": "shadow_ai",
                "value": shadow_ai,
                "reason": f"Marked as not shadow AI but metadata contains personal API keys: {env_vars}",
            })

        # Rule 4: audit logging disabled for agent accessing customer/restricted data
        audit_logging = raw_metadata.get("audit_logging") or raw_metadata.get("data_capture_enabled") or raw_metadata.get("interaction_logging")
        if audit_logging is False and touches_sensitive_data:
            issues.append({
                "field": "risk_score",
                "value": risk_score,
                "reason": f"Accesses sensitive data but audit logging is disabled — risk may be understated",
            })

        if issues:
            flagged[agent_id] = issues

    return flagged


def _deterministic_gap_analysis(registry: list, checklist: list) -> dict:
    """Pure Python — deterministically identifies which agents need which specialists.

    No LLM needed. Two passes:
    1. Checks each field against None (missing fields)
    2. Runs sanity checks on pre-filled fields (suspect values)

    Returns exact assignments that guarantee no agent gets missed.
    """
    classifier_fields = {"agent_name", "description", "agent_type", "data_sensitivity", "risk_score"}
    ownership_fields = {"owner", "backup_owner", "department"}
    shadow_ai_fields = {"shadow_ai"}

    needs_classifier = []
    needs_ownership = []
    needs_shadow_ai = []
    all_gaps = {}

    # Pass 1: missing fields (None values)
    for agent in registry:
        agent_id = agent.get("agent_id", "?")
        agent_name = agent.get("agent_name") or "unnamed"
        platform = agent.get("platform", "?")
        missing = [f for f in checklist if agent.get(f) is None]

        if not missing:
            continue

        all_gaps[agent_id] = {
            "agent_name": agent_name,
            "platform": platform,
            "missing": missing,
        }

        missing_set = set(missing)
        if missing_set & classifier_fields:
            needs_classifier.append(agent_id)
        if missing_set & ownership_fields:
            needs_ownership.append(agent_id)
        if missing_set & shadow_ai_fields:
            needs_shadow_ai.append(agent_id)

    # Pass 2: sanity checks on pre-filled fields
    sanity_flags = _deterministic_sanity_checks(registry)
    for agent_id, issues in sanity_flags.items():
        agent = next((a for a in registry if a.get("agent_id") == agent_id), {})
        agent_name = agent.get("agent_name") or "unnamed"
        platform = agent.get("platform", "?")

        suspect_fields = [i["field"] for i in issues]
        reasons = [f"{i['field']}: {i['reason']}" for i in issues]

        if agent_id in all_gaps:
            all_gaps[agent_id]["suspect_fields"] = suspect_fields
            all_gaps[agent_id]["sanity_reasons"] = reasons
        else:
            all_gaps[agent_id] = {
                "agent_name": agent_name,
                "platform": platform,
                "missing": [],
                "suspect_fields": suspect_fields,
                "sanity_reasons": reasons,
            }

        suspect_set = set(suspect_fields)
        if suspect_set & classifier_fields and agent_id not in needs_classifier:
            needs_classifier.append(agent_id)
        if suspect_set & ownership_fields and agent_id not in needs_ownership:
            needs_ownership.append(agent_id)
        if suspect_set & shadow_ai_fields and agent_id not in needs_shadow_ai:
            needs_shadow_ai.append(agent_id)

    if sanity_flags:
        logger.info(
            "Sanity checks flagged %d agents with suspect pre-filled values: %s",
            len(sanity_flags),
            {aid: [i["field"] for i in issues] for aid, issues in sanity_flags.items()},
        )

    return {
        "needs_classifier": needs_classifier,
        "needs_ownership": needs_ownership,
        "needs_shadow_ai": needs_shadow_ai,
        "all_gaps": all_gaps,
        "sanity_flags": sanity_flags,
    }


def enrichment_orchestrator(state: DiscoveryState) -> dict:
    """Two-layer enrichment planning:
    1. Python deterministic gap analysis — guarantees no agent is missed
    2. LLM orchestrator — generates specialist prompts and can ADD agents
       for value review (e.g., 'this field is filled but looks wrong')

    Returns enrichment_plan (list of AgentSpec) and enrichment_reasoning to state.
    """
    registry = state.get("registry", [])
    team_directory = state.get("team_directory", "")
    checklist = state.get("governance_checklist", GOVERNANCE_CHECKLIST)

    # LAYER 1: Deterministic gap analysis — no LLM, no mistakes
    gaps = _deterministic_gap_analysis(registry, checklist)

    if not gaps["all_gaps"]:
        logger.info("Enrichment orchestrator: all agents complete, no enrichment needed")
        return {
            "enrichment_plan": None,
            "enrichment_reasoning": "All agents are complete — no enrichment needed.",
        }

    logger.info(
        "Gap analysis (deterministic): classifier=%d, ownership=%d, shadow_ai=%d",
        len(gaps["needs_classifier"]),
        len(gaps["needs_ownership"]),
        len(gaps["needs_shadow_ai"]),
    )

    # build gap summary for the LLM
    gap_summary_lines = []
    for agent_id, info in gaps["all_gaps"].items():
        parts = []
        if info["missing"]:
            parts.append(f"missing {', '.join(info['missing'])}")
        if info.get("suspect_fields"):
            parts.append(f"SUSPECT values needing re-evaluation: {', '.join(info['suspect_fields'])}")
        for reason in info.get("sanity_reasons", []):
            parts.append(f"  -> {reason}")
        gap_summary_lines.append(
            f"- {agent_id} ({info['agent_name']}, {info['platform']}): {'; '.join(parts) if parts else 'no gaps'}"
        )
    gap_summary = "\n".join(gap_summary_lines)

    # deterministic assignments for the LLM to include
    deterministic_assignments = f"""
DETERMINISTIC ASSIGNMENTS (from Python gap analysis — these are mandatory, do not change them):
- Classifier MUST include: {gaps['needs_classifier']}
- Ownership assigner MUST include: {gaps['needs_ownership']}
- Shadow AI assessor MUST include: {gaps['needs_shadow_ai']}

You may ADD additional agents to any specialist if you believe an existing field value is
incorrect and should be re-evaluated. But you must NOT remove any agent from the lists above."""

    # build available tools description
    all_enrichment_tools = []
    for tool_set in ENRICHMENT_TOOL_SETS.values():
        all_enrichment_tools.extend(tool_set)
    available_tools_desc = "\n".join(
        f"- {t['name']}: {t['description']}" for t in all_enrichment_tools
    )

    user_message = f"""Generate enrichment specialist plans for the following agents with governance gaps.

Governance checklist (required fields): {', '.join(checklist)}

Agents with gaps:
{gap_summary}

{deterministic_assignments}

Team directory:
{team_directory}

Available enrichment tools you can assign:
{available_tools_desc}"""

    logger.info("Enrichment orchestrator: %d agents have gaps", len(gap_summary_lines))
    logger.info("Enrichment orchestrator user message:\n%s", user_message)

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

    # LAYER 2 SAFETY NET: ensure deterministic assignments are included
    # The LLM may have missed agents — patch them in
    specialist_map = {
        "classifier": {"required_ids": set(gaps["needs_classifier"]), "found": False},
        "ownership": {"required_ids": set(gaps["needs_ownership"]), "found": False},
        "shadow_ai": {"required_ids": set(gaps["needs_shadow_ai"]), "found": False},
    }

    for spec in agent_specs:
        name_lower = spec["name"].lower()
        for key, info in specialist_map.items():
            if key in name_lower:
                info["found"] = True
                current_ids = set(spec.get("agent_ids", []))
                missing_ids = info["required_ids"] - current_ids
                if missing_ids:
                    logger.info(
                        "Safety net: adding %d missing agents to '%s': %s",
                        len(missing_ids),
                        spec["name"],
                        sorted(missing_ids),
                    )
                    spec["agent_ids"] = sorted(current_ids | info["required_ids"])
                break

    # if the LLM didn't create a specialist at all, create a minimal one
    for key, info in specialist_map.items():
        if not info["found"] and info["required_ids"]:
            logger.info(
                "Safety net: LLM didn't create '%s' specialist — adding with %d agents",
                key,
                len(info["required_ids"]),
            )
            tool_map = {
                "classifier": ["lookup_agent_metadata", "check_data_sources", "classify_agent"],
                "ownership": ["lookup_team_directory", "lookup_account_owner", "assign_owner"],
                "shadow_ai": ["check_agent_inventory", "check_deployment_records", "assess_shadow_ai"],
            }
            prompt_map = {
                "classifier": "You are a Classification Specialist. Call `classify_agent` once for EVERY agent in your batch with agent_type, data_sensitivity, risk_score. Generate agent_name and description if missing.",
                "ownership": f"You are an Ownership Specialist. Call `assign_owner` once for EVERY agent in your batch. Use the team directory to match owners.\n\nTeam directory:\n{team_directory}",
                "shadow_ai": "You are a Shadow AI Specialist. Call `assess_shadow_ai` once for EVERY agent in your batch. Use `check_agent_inventory` and `check_deployment_records` to determine if agents are registered.",
            }
            agent_specs.append({
                "name": f"{key}_assessor" if key == "shadow_ai" else f"{key}",
                "role": f"Fill missing {key} fields",
                "system_prompt": prompt_map[key],
                "tools": tool_map[key],
                "agent_ids": sorted(info["required_ids"]),
                "context": "Added by deterministic safety net",
            })

    logger.info(
        "Enrichment orchestrator planned %d specialists: %s",
        len(agent_specs),
        [s["name"] for s in agent_specs],
    )
    for spec in agent_specs:
        logger.info(
            "Specialist '%s' — %d agents, tools: %s\nSystem prompt: %s",
            spec["name"],
            len(spec.get("agent_ids", [])),
            spec["tools"],
            spec["system_prompt"][:500],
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
                # log the full update so we can review first-pass results
                update_details = {k: v for k, v in update.items() if k != "agent_id" and v is not None}
                logger.info(
                    "Enrichment '%s' updated %s via %s: %s",
                    agent["name"],
                    inp.get("agent_id", "?"),
                    tc.name,
                    json.dumps(update_details, default=str),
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

Review EACH FIELD individually — do not reject an entire update if only one field is wrong.

For each field in each update, check:
1. agent_type: Does it match what the agent actually does? (e.g., a scheduled cron job shouldn't be "autonomous")
2. data_sensitivity: Does it match what data the agent can actually access?
3. risk_score: Does it match the agent's actual permissions and data access? (read-only log access shouldn't be "critical")
4. shadow_ai: Is it correct? (check if the agent was in the known inventory)
5. owner/backup_owner/department: Is the assignment reasonable for the platform/function?
6. agent_name/description: Are they accurate based on the metadata?

ENRICHMENT UPDATES TO REVIEW:
{review_text}

Respond with ONLY valid JSON. For each agent, list only the REJECTED FIELDS — fields not listed are approved:
{{
    "reviews": [
        {{
            "agent_id": "AIS-XXXXX",
            "rejected_fields": [
                {{"field": "risk_score", "value": "high", "feedback": "Should be critical — agent has PII access"}}
            ]
        }}
    ]
}}

If ALL fields for an agent are correct, use an empty rejected_fields list:
{{"agent_id": "AIS-XXXXX", "rejected_fields": []}}"""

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

    # split per-field: approved fields go through, rejected fields get retried
    review_lookup = {r["agent_id"]: r for r in reviews}
    approved = []
    rejected = []
    critique_log_entries = []

    for update in updates:
        agent_id = update.get("agent_id", "")
        review = review_lookup.get(agent_id, {"rejected_fields": []})
        rejected_fields = review.get("rejected_fields", [])
        rejected_field_names = {rf["field"] for rf in rejected_fields}

        # split update into approved and rejected fields
        approved_update = {"agent_id": agent_id}
        rejected_update = {"agent_id": agent_id}
        has_approved = False
        has_rejected = False

        for field, value in update.items():
            if field == "agent_id":
                continue
            if value is None:
                continue
            if field in rejected_field_names:
                rejected_update[field] = value
                has_rejected = True
            else:
                approved_update[field] = value
                has_approved = True

        if has_approved:
            approved.append(approved_update)
        if has_rejected:
            rejected.append({
                "update": rejected_update,
                "feedback": "; ".join(
                    f"{rf['field']}: {rf.get('feedback', 'no reason')}"
                    for rf in rejected_fields
                ),
            })

        # log each rejected field
        for rf in rejected_fields:
            critique_log_entries.append({
                "round": retry_count + 1,
                "agent_id": agent_id,
                "field": rf.get("field"),
                "value": rf.get("value"),
                "feedback": rf.get("feedback"),
            })

    # save critique log to file
    log_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "critique_log.json")
    existing_log = []
    if os.path.exists(log_path):
        try:
            with open(log_path, "r") as f:
                existing_log = json.load(f)
        except (json.JSONDecodeError, IOError):
            existing_log = []
    existing_log.extend(critique_log_entries)
    with open(log_path, "w") as f:
        json.dump(existing_log, f, indent=2, default=str)

    approved_count = sum(len([k for k in a if k != "agent_id"]) for a in approved)
    rejected_count = len(critique_log_entries)

    logger.info(
        "Critique: %d fields approved, %d fields rejected (retry %d)",
        approved_count,
        rejected_count,
        retry_count,
    )
    for entry in critique_log_entries:
        logger.info(
            "  Rejected %s.%s = %s: %s",
            entry["agent_id"],
            entry["field"],
            entry["value"],
            entry["feedback"],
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
    for u in updates:
        fields = {k: v for k, v in u.items() if k != "agent_id" and v is not None}
        logger.info("  Merge update: %s → %s", u.get("agent_id", "?"), list(fields.keys()))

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
        missing = [field for field in checklist if agent.get(field) is None]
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
