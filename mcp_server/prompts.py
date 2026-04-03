"""
MCP Prompt templates.

Reusable prompt templates that clients can invoke with arguments:
- agent_risk_analysis: Analyze a specific agent's risk profile
- executive_summary: Summarize discovery + review results for leadership
- remediation_plan: Write a remediation plan for a flagged agent
"""
from mcp_server.types import PromptDefinition


ALL_PROMPTS = [
    PromptDefinition(
        name="agent_risk_analysis",
        description="Analyze a specific agent's risk profile. Examines permissions, data sensitivity, shadow AI status, ownership, and indirect access potential.",
        template="""Analyze the risk profile for agent {agent_id} based on the following data from the Agent Identity Security registry.

Pull the agent's full details using the get_agent tool, then evaluate:

1. **Permission Risk**: Are the agent's permissions appropriate for its function? Any excessive access?
2. **Data Sensitivity**: What data can this agent access? Is the sensitivity classification correct?
3. **Shadow AI Status**: Is this agent registered and governed, or is it shadow AI?
4. **Ownership**: Does it have appropriate owners? Is ownership confidence high?
5. **Indirect Access**: Who can invoke this agent? Do they gain elevated permissions through it?
6. **Policy Compliance**: Does this agent comply with all 8 security policies?

Provide a risk rating (low/medium/high/critical) with specific justification.""",
        arguments=[
            {
                "name": "agent_id",
                "description": "The agent ID to analyze (e.g., AIS-00001)",
                "required": True,
            },
        ],
    ),
    PromptDefinition(
        name="executive_summary",
        description="Generate an executive summary of the latest discovery and access review results for non-technical leadership.",
        template="""Generate an executive summary of the Agent Identity Security findings for leadership review.

Use the get_governance_status tool and read the ais://registry resource to gather data, then produce a brief report covering:

1. **Discovery Overview**: How many AI agents were found across which platforms
2. **Shadow AI**: How many unregistered/unmonitored agents were discovered
3. **Governance Status**: How many agents are fully governed vs have gaps
4. **Top Risks**: The most critical findings from access review
5. **Recommended Actions**: Top 3 priorities for the security team

Keep it concise — this is for a VP or CISO who needs the headline, not the details. Use bullet points. No more than one page.""",
        arguments=None,
    ),
    PromptDefinition(
        name="remediation_plan",
        description="Write a specific remediation plan for a flagged agent with steps, owners, and timeline.",
        template="""Create a remediation plan for agent {agent_id}.

Pull the agent's full details using the get_agent tool and read the ais://policies resource, then write a plan covering:

1. **Current Issues**: What violations or risks were identified
2. **Remediation Steps**: Specific actions to resolve each issue (e.g., "revoke s3:PutObject from role X", "assign owner from Cloud Infrastructure team")
3. **Owner**: Who should execute each step (reference the team directory)
4. **Timeline**: Urgency based on severity — critical (24h), high (48h), medium (1 week), low (next review cycle)
5. **Verification**: How to confirm each step was completed

Be specific and actionable — not "review permissions" but "remove Customer_Financial_Data__c read access from case-routing-bot".""",
        arguments=[
            {
                "name": "agent_id",
                "description": "The agent ID to remediate (e.g., AIS-00003)",
                "required": True,
            },
        ],
    ),
]

PROMPT_CATEGORIES = {
    "analysis": [ALL_PROMPTS[0]],
    "reporting": [ALL_PROMPTS[1]],
    "remediation": [ALL_PROMPTS[2]],
}
