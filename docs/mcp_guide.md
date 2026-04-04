# MCP Server Guide — Agent Identity Security

This guide walks through using the Agent Identity Security system through Claude Desktop via the MCP (Model Context Protocol) server.

The MCP server exposes the full governance workflow conversationally — discover agents, check governance gaps, investigate risks, update agents, and generate reports.

---

## Setup

The MCP server is configured in Claude Desktop's config:

```json
{
  "mcpServers": {
    "agent-identity-security": {
      "command": "c:\\path\\to\\sailpoint_ais\\venv\\Scripts\\python.exe",
      "args": ["-m", "mcp_server.server"],
      "env": {
        "PYTHONPATH": "c:\\path\\to\\sailpoint_ais"
      }
    }
  }
}
```

After restarting Claude Desktop, the server provides 5 tools, 4 resources, and 3 prompts.

---

## Available Tools

| Tool | Description |
|---|---|
| `run_discovery` | Run the full discovery & enrichment pipeline across all platforms |
| `run_access_review` | Review agent access against security policies |
| `get_agent` | Get full details for a specific agent by ID |
| `get_governance_status` | Check governance checklist completion across all agents |
| `update_agent` | Update specific fields on an agent |

## Available Resources

| Resource | Description |
|---|---|
| `ais://registry` | Full agent registry from last discovery |
| `ais://policies` | Security policies (8 rules) |
| `ais://team-directory` | Org chart and platform ownership |
| `ais://governance-checklist` | Required fields for good standing |

## Available Prompts

| Prompt | Description |
|---|---|
| `agent_risk_analysis` | Deep risk analysis for a specific agent |
| `executive_summary` | Leadership summary of discovery + review results |
| `remediation_plan` | Specific remediation steps for a flagged agent |

---

## Guided Flows

### Flow 1: Check Governance Status

**Prompt:** "Check the governance status of my AI agents and tell me which ones have gaps"

Claude reads the registry and checks each agent against the governance checklist. It returns a summary showing which agents are fully governed and which have missing fields.

![Governance Status Dashboard](screenshots/01_governance_status.png)

---

### Flow 2: Investigate a Risky Agent

**Prompt:** "Tell me about agent AIS-00003 — what are the risks?"

Claude calls `get_agent` and analyzes the metadata. It identifies shadow AI status, data sensitivity, missing governance, and potential risks.

![Agent Investigation](screenshots/02_agent_investigation.png)

---

### Flow 3: Update an Agent

**Prompt:** "Update AIS-00003 — set owner to Jane Smith, backup_owner to Rachel Torres, department to Cloud Infrastructure"

Claude calls `update_agent` and confirms the changes. The registry file is updated immediately.

![Remediate Agent](screenshots/03_remediate_agent.png)

---

### Flow 4: Verify Changes

**Prompt:** "Show me the governance status again — did the update help?"

Claude checks governance status again and shows the before/after improvement.

![Classify and Assign Ownership](screenshots/04_classify_and_assign.png)

![Apply Updates](screenshots/05_apply_updates.png)

![Governance Progress](screenshots/06_governance_progress.png)

---

### Flow 5: Risk Analysis (Prompt Template)

**Prompt:** "Run the agent risk analysis for AIS-00002"

Claude uses the `agent_risk_analysis` prompt template, pulls the agent data, and generates a comprehensive risk assessment covering permissions, data sensitivity, shadow AI status, ownership, and indirect access potential.

<!-- TODO: Add risk analysis screenshot -->

---

### Flow 6: Executive Summary

**Prompt:** "Give me an executive summary of the agent security findings for my leadership team"

Claude uses the `executive_summary` prompt template, reads the registry and governance status, and produces a brief report for non-technical stakeholders.

![Executive Summary](screenshots/07_executive_summary.png)

---

### Flow 7: Remediation Plan

**Prompt:** "Create a remediation plan for AIS-00003"

Claude uses the `remediation_plan` prompt template, pulls the agent details and policies, and writes a specific plan with steps, owners, and timeline.

<!-- TODO: Add remediation plan screenshot -->

---

### Flow 8: Run Discovery (Full Pipeline)

**Prompt:** "Scan my environment for AI agents"

Claude calls `run_discovery` which triggers the full Graph 1 pipeline — orchestrator, parallel scanners, registry, enrichment, critique loop. Returns a summary of what was found.

**Note:** This takes several minutes due to multiple LLM calls.

<!-- TODO: Add discovery results screenshot -->

---

### Flow 9: Run Access Review

**Prompt:** "Review all my agents' access against security policies"

Claude calls `run_access_review` which triggers Graph 2 — orchestrator, parallel reviewers, certification report. Returns violation counts and the full report.

<!-- TODO: Add access review screenshot -->

---

### Flow 10: External Platform Connector

A separate MCP server (`agent-platform-connector`) simulates a corporate platform with 2 agents. Claude Desktop connects to both MCP servers and bridges them.

**Prompt:** "List the agents from the platform connector"

Claude calls `list_agents` on the external MCP server and returns the 2 agents with their metadata.

![External MCP — List Agents](screenshots/08_external_mcp_list.png)

---

### Flow 11: Cross-Platform Governance Check

**Prompt:** "Check the governance status of those 2 agents — what fields are they missing?"

Claude analyzes the external agents against the governance checklist, identifying gaps and flagging shadow AI signals.

![External MCP — Governance Check](screenshots/09_external_mcp_governance.png)

---

### Flow 12: Remediate External Agents

**Prompt:** "The candidate-screener looks like shadow AI. Set shadow_ai to true, agent_type to autonomous, data_sensitivity to restricted, risk_score to high. Assign it to Emily Davis in HR."

Claude uses the `update_agent` tool to fill in the governance gaps on the external agent, bringing it into compliance.

<!-- TODO: Add remediation screenshot -->

---

## The Governance Workflow

The MCP server enables a complete conversational governance workflow:

```
1. "Scan my environment"               → run_discovery
2. "What did you find?"                 → get_governance_status
3. "Tell me about this risky one"       → get_agent + risk analysis
4. "Fix the ownership"                  → update_agent
5. "Check status again"                 → get_governance_status
6. "Review access for all agents"       → run_access_review
7. "Summarize for my CISO"              → executive_summary prompt
8. "Write a remediation plan"           → remediation_plan prompt
9. "Pull agents from platform connector" → external MCP → governance check
```

This is the value prop: security teams interact with the governance system through natural language instead of dashboards and forms.
