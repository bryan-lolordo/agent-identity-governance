"""
Discovery orchestrator + routing function.

1. discovery_orchestrator (node) — LLM analyzes environment, generates scanner AgentSpecs
2. route_to_scanners (routing function) — returns Send objects for parallel fan-out

Same pattern as V2 deep_supervisor + route_to_agents.
"""
import os
import json
import logging
from anthropic import Anthropic, APIError, APITimeoutError, APIConnectionError, RateLimitError
from langgraph.types import Send
from state import DiscoveryState, AgentSpec
from prompts import DISCOVERY_ORCHESTRATOR_SYSTEM_PROMPT, DISCOVERY_ORCHESTRATOR_BACKGROUND
from tools import ALL_SCANNER_TOOLS, REPORT_DISCOVERED_AGENT_TOOL, FLAG_SUSPICIOUS_ACTIVITY_TOOL, TOOL_REGISTRY

logger = logging.getLogger(__name__)
client = Anthropic()
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-20250514")


def discovery_orchestrator(state: DiscoveryState) -> dict:
    """LLM analyzes environment config and decides which platform scanners to spawn.

    Returns scanner_plan (list of AgentSpec) and plan_reasoning to state.
    The routing function (route_to_scanners) reads these and returns Send objects.
    """
    environment_config = state.get("environment_config", "")

    # build available tools description for the orchestrator
    available_tools_desc = "\n".join(
        f"- {t['name']}: {t['description']}" for t in ALL_SCANNER_TOOLS
    )

    user_message = f"""Analyze this environment and decide which platform scanners to spawn:

{environment_config}

Available scanner tools you can assign:
{available_tools_desc}"""

    logger.info("Discovery orchestrator: analyzing environment to build scanner plan")

    try:
        response = client.messages.create(
            model=LLM_MODEL,
            max_tokens=4000,
            system=[
                {
                    "type": "text",
                    "text": DISCOVERY_ORCHESTRATOR_SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                },
                {
                    "type": "text",
                    "text": DISCOVERY_ORCHESTRATOR_BACKGROUND,
                    "cache_control": {"type": "ephemeral"},
                },
            ],
            messages=[{"role": "user", "content": user_message}],
        )
    except RateLimitError as e:
        logger.error("Discovery orchestrator rate limited: %s", e)
        raise  # let RetryPolicy handle backoff
    except APITimeoutError as e:
        logger.error("Discovery orchestrator timed out: %s", e)
        raise  # let RetryPolicy handle retry
    except APIConnectionError as e:
        logger.error("Discovery orchestrator connection failed: %s", e)
        raise  # let RetryPolicy handle retry
    except APIError as e:
        logger.error("Discovery orchestrator API call failed: %s", e)
        return {"scanner_plan": [], "plan_reasoning": f"API error: {e}"}

    # parse the LLM's scanner plan
    raw = next(
        (block.text for block in response.content if hasattr(block, "text")), "{}"
    )

    # strip markdown fences if present
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
    if raw.endswith("```"):
        raw = raw[:-3]
    raw = raw.strip()

    try:
        plan = json.loads(raw)
    except json.JSONDecodeError:
        logger.error("Failed to parse scanner plan JSON: %s", raw[:200])
        return {"scanner_plan": [], "plan_reasoning": f"JSON parse error: {raw[:100]}"}

    # convert raw plan to typed AgentSpec list
    agent_specs = []
    for agent_raw in plan.get("agents", []):
        # resolve tool names to full tool definitions
        tool_names = agent_raw.get("tool_names", [])
        tools = [
            TOOL_REGISTRY[name]
            for name in tool_names
            if name in TOOL_REGISTRY
        ]

        # every scanner gets the reporting tools automatically
        for rt in [REPORT_DISCOVERED_AGENT_TOOL, FLAG_SUSPICIOUS_ACTIVITY_TOOL]:
            if rt["name"] not in [t["name"] for t in tools]:
                tools.append(rt)

        spec: AgentSpec = {
            "name": agent_raw["name"],
            "role": agent_raw.get("role", ""),
            "system_prompt": agent_raw.get("system_prompt", ""),
            "tools": [t["name"] for t in tools],
            "agent_ids": [],  # scanners don't work on existing agents
            "context": agent_raw.get("context", None),
        }
        agent_specs.append(spec)

    reasoning = plan.get("reasoning", "")
    logger.info(
        "Discovery orchestrator planned %d scanners: %s",
        len(agent_specs),
        [s["name"] for s in agent_specs],
    )

    return {
        "scanner_plan": agent_specs,
        "plan_reasoning": reasoning,
    }


def route_to_scanners(state: DiscoveryState) -> list[Send]:
    """Routing function that returns Send objects for parallel fan-out.

    Called via add_conditional_edges after discovery_orchestrator.
    Each Send targets 'execute_scanner' with an isolated payload.
    """
    scanner_specs = state.get("scanner_plan") or []
    environment_config = state.get("environment_config", "")

    return [
        Send("execute_scanner", {
            "agent_spec": spec,
            "environment_config": environment_config,
        })
        for spec in scanner_specs
    ]
