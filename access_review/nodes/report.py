"""
Certification report node — generates an audit-ready report from all review findings.

LLM produces a structured report covering:
- Executive summary
- Per-agent review results (approved, flagged, violations)
- Indirect access paths discovered
- Remediation recommendations with priority
- Compliance status against each policy
"""
import os
import json
import logging
from anthropic import Anthropic, APIError, APITimeoutError, APIConnectionError, RateLimitError
from state import AccessReviewState

logger = logging.getLogger(__name__)
client = Anthropic()
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-20250514")


def generate_certification_report(state: AccessReviewState) -> dict:
    """Generate an audit-ready access certification report."""
    registry = state.get("registry", [])
    policies = state.get("security_policies", "")
    findings = state.get("review_findings", [])

    # build stats
    total_agents = len(registry)
    approved = [f for f in findings if f.get("finding_type") == "approved"]
    violations = [f for f in findings if f.get("finding_type") != "approved"]
    by_type = {}
    for f in findings:
        ft = f.get("finding_type", "unknown")
        by_type[ft] = by_type.get(ft, 0) + 1
    by_severity = {}
    for f in violations:
        sev = f.get("severity", "unknown")
        by_severity[sev] = by_severity.get(sev, 0) + 1

    findings_json = json.dumps(findings, indent=2, default=str)
    registry_json = json.dumps(registry, indent=2, default=str)

    user_message = f"""Generate an audit-ready access certification report.

Security policies:
{policies}

Agent registry ({total_agents} agents):
{registry_json}

Review findings ({len(findings)} total):
{findings_json}

Stats:
- Agents reviewed: {total_agents}
- Approved: {len(approved)}
- Findings/violations: {len(violations)}
- By type: {json.dumps(by_type)}
- Violations by severity: {json.dumps(by_severity)}

Generate a structured certification report with:
1. Executive summary (2-3 sentences)
2. Per-agent results table (agent name, status, key findings)
3. Critical and high severity findings (detailed)
4. Indirect access paths discovered
5. Remediation recommendations (prioritized by severity)
6. Policy compliance summary (which policies have violations)
7. Overall certification decision (certify with exceptions / do not certify / certify)"""

    try:
        response = client.messages.create(
            model=LLM_MODEL,
            max_tokens=4000,
            messages=[{"role": "user", "content": user_message}],
        )
    except (RateLimitError, APITimeoutError, APIConnectionError) as e:
        logger.error("Certification report transient error: %s", e)
        raise  # let RetryPolicy handle
    except APIError as e:
        logger.error("Certification report API call failed: %s", e)
        return {"certification_report": f"Report generation failed: {e}"}

    report = next(
        (block.text for block in response.content if hasattr(block, "text")), ""
    )

    logger.info("Certification report generated (%d chars)", len(report))
    return {"certification_report": report}
