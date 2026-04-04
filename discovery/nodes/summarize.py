"""
Summarize node — generates a final scan summary after discovery and enrichment.

LLM produces a human-readable report covering:
- How many agents discovered, across which platforms
- How many shadow AI flagged
- How many false positives filtered out
- Governance checklist completion status
- Unresolved gaps requiring manual attention
"""
import os
import json
import logging
from anthropic import Anthropic, APIError, APITimeoutError, APIConnectionError, RateLimitError
from state import DiscoveryState, GOVERNANCE_CHECKLIST

logger = logging.getLogger(__name__)
client = Anthropic()
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-20250514")


def summarize(state: DiscoveryState) -> dict:
    """Generate a final discovery and enrichment summary."""
    registry = state.get("registry", [])
    unresolved = state.get("unresolved_gaps")
    checklist = state.get("governance_checklist", GOVERNANCE_CHECKLIST)

    # build stats for the LLM
    total = len(registry)
    by_platform = {}
    shadow_count = 0
    complete_count = 0
    for agent in registry:
        platform = agent.get("platform", "unknown")
        by_platform[platform] = by_platform.get(platform, 0) + 1
        if agent.get("shadow_ai"):
            shadow_count += 1
        missing = [f for f in checklist if agent.get(f) is None]
        if not missing:
            complete_count += 1

    registry_json = json.dumps(registry, indent=2, default=str)

    user_message = f"""Generate a discovery and enrichment summary report.

Registry ({total} agents):
{registry_json}

Stats:
- Total agents discovered: {total}
- By platform: {json.dumps(by_platform)}
- Shadow AI flagged: {shadow_count}
- Fully governed (all checklist fields complete): {complete_count}
- Unresolved gaps: {json.dumps(unresolved) if unresolved else "None"}

Governance checklist: {', '.join(checklist)}

Write a concise, audit-ready summary covering:
1. Discovery overview (what was scanned, what was found)
2. Shadow AI findings
3. Governance status (how many complete vs gaps remaining)
4. Key risks identified
5. Recommended next steps"""

    try:
        response = client.messages.create(
            model=LLM_MODEL,
            max_tokens=2000,
            messages=[{"role": "user", "content": user_message}],
        )
    except (RateLimitError, APITimeoutError, APIConnectionError) as e:
        logger.error("Summarize transient error: %s", e)
        raise  # let RetryPolicy handle
    except APIError as e:
        logger.error("Summarize API call failed: %s", e)
        return {"scan_summary": f"Summary generation failed: {e}"}

    summary = next(
        (block.text for block in response.content if hasattr(block, "text")), ""
    )

    logger.info("Scan summary generated (%d chars)", len(summary))
    return {"scan_summary": summary}
