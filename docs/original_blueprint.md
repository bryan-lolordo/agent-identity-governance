# Agent Identity Security — Project Blueprint

> **Purpose:** Build a working agentic system that demonstrates the core capabilities of SailPoint's Agent Identity Security product using LangGraph and LangChain. This is a portfolio/interview project for an Advisory Solutions Consultant — Agentic AI role at SailPoint (pre-sales).

---

## Context

SailPoint's Agent Identity Security applies Identity Governance and Administration (IGA) to AI agents instead of human users. It answers: *who are the AI agents in my environment, what can they access, who owns them, and is that access appropriate?*

This project builds a LangGraph-based system that demonstrates these four core use cases:

| Use Case | What It Does |
|---|---|
| **Shadow AI Discovery** | Scan cloud platforms to find unmonitored/unregistered AI agents — the "shadow AI" risk |
| **Agent Registry & Onboarding** | Automatically register discovered agents with a unique identity, business context, and access metadata |
| **Ownership Assignment** | Link every AI agent to one or more human owners for accountability, traceability, and succession planning |
| **Access Certification** | Review AI agent permissions against security policies, flag excessive/inappropriate access, detect indirect access pathways where humans gain entitlements through AI agents |

**Product reference:** https://www.sailpoint.com/products/agent-identity-security

---

## Architecture — Two LangGraph Graphs

### Graph 1: Discovery & Registration

Scans cloud platforms in parallel, discovers AI agents, enriches them with identity context, and registers them in a central registry.

```
START
  |
discovery_orchestrator
  (LLM analyzes the target environment config)
  (decides which platform scanners to spawn)
  (outputs a plan as structured JSON — list of AgentSpec objects)
  |
route_to_scanners (returns Send objects for parallel fan-out)
  | | | | (parallel via Send API)
scan_aws  scan_azure  scan_gcp  scan_salesforce  scan_copilot_studio
  (each scanner uses platform-specific tools)
  (each reports findings via report_discovered_agent tool)
  | | | | (findings merge via operator.add reducer)
  |
classify_and_enrich
  (LLM enriches each discovered agent with:)
  (  - risk_score: low/medium/high/critical)
  (  - agent_type: autonomous/copilot/workflow/scheduled)
  (  - data_sensitivity: what data can this agent access?)
  (  - shadow_ai: true/false — is this a known, governed agent?)
  |
assign_ownership
  (LLM recommends human owner(s) based on:)
  (  - which team/department deployed the agent)
  (  - org structure and responsibility mapping)
  (  - succession planning — backup owner if primary leaves)
  |
register_agents
  (write enriched agent identities to the registry)
  (flag shadow AI agents for immediate review)
  |
END
```

### Graph 2: Access Review & Remediation

Pulls registered agents, reviews their permissions against policy, runs a critique loop to validate assessments, and generates a certification report.

```
START
  |
load_registry
  (pull all registered agents and their current access)
  (pull security policies / access rules)
  |
select_agent <-----------------------------------------+
  (pick next agent that needs review)                  |
  (Command routing — loops through registry)           |
  |                                                    |
review_access                                          |
  (LLM evaluates agent's permissions against policy)   |
  (checks for: excessive permissions, unused access,   |
   indirect pathways where humans gain access           |
   through the agent, policy violations)               |
  |                                                    |
critique_review                                        |
  (reflection — is the assessment accurate?)           |
  |-- rejected -> retry_review -> review_access        |
  |                                                    |
decision                                               |
  |-- excessive -> recommend_remediation               |
  |     (specific actions: revoke, downgrade, flag)    |
  |-- appropriate -> approve_access                    |
  |                                                    |
mark_reviewed -----------------------------------------+
  | (all agents reviewed)
  |
generate_certification_report
  (summary of all reviews, flags, remediations)
  (audit-ready output)
  |
END
```

---

## State Schemas

### Graph 1 State — `DiscoveryState`

```python
from typing import TypedDict, Annotated
import operator

class DiscoveredAgent(TypedDict):
    agent_id: str                  # unique identifier
    agent_name: str                # human-readable name
    platform: str                  # aws | azure | gcp | salesforce | copilot_studio
    agent_type: str                # autonomous | copilot | workflow | scheduled
    description: str               # what does this agent do
    permissions: list[str]         # list of access permissions / entitlements
    data_access: list[str]         # what data sources can it reach
    data_sensitivity: str          # public | internal | confidential | restricted
    risk_score: str                # low | medium | high | critical
    shadow_ai: bool                # true if unregistered / unmonitored
    owner: str | None              # assigned human owner
    backup_owner: str | None       # succession planning
    department: str | None         # owning team/department
    discovered_by: str             # which scanner found it
    raw_metadata: dict             # platform-specific metadata

class DiscoveryState(TypedDict):
    environment_config: str                                        # input — target environment description
    scanner_plan: list[dict]                                       # orchestrator's plan for which scanners to run
    discovered_agents: Annotated[list[DiscoveredAgent], operator.add]  # accumulates across parallel scanners
    registry: list[DiscoveredAgent]                                # final enriched + registered agents
    shadow_ai_alerts: Annotated[list[str], operator.add]           # flagged shadow AI findings
    scan_summary: str                                              # final summary
```

### Graph 2 State — `AccessReviewState`

```python
class AccessReview(TypedDict):
    agent_id: str
    agent_name: str
    status: str                    # pending | approved | flagged | remediated
    findings: list[str]            # what was found during review
    excessive_permissions: list[str]
    indirect_access_paths: list[str]  # humans gaining access through this agent
    recommendation: str            # approve | revoke | downgrade | flag_for_review
    reviewer_confidence: str       # high | medium | low
    remediation_actions: list[str] # specific actions to take

class AccessReviewState(TypedDict):
    registry: list[DiscoveredAgent]                              # input — agents to review
    security_policies: str                                       # access rules and constraints
    reviews: Annotated[list[AccessReview], operator.add]         # accumulates review results
    current_agent_index: int                                     # which agent is being reviewed
    current_review: AccessReview | None                          # active review
    review_attempt: int                                          # critique retry counter
    max_review_attempts: int                                     # max retries for critique loop
    certification_report: str                                    # final audit-ready report
```

---

## Structured Tools

These are the typed tools agents use to report findings — no JSON parsing, no free-text extraction.

```python
# Graph 1 — Discovery tools
report_discovered_agent:
    """Scanner agents call this to report each AI agent they find."""
    agent_name: str
    platform: str
    description: str
    permissions: list[str]
    data_access: list[str]
    raw_metadata: dict

flag_shadow_ai:
    """Flag an agent as shadow AI — unregistered, unmonitored."""
    agent_name: str
    platform: str
    risk_reason: str

assign_owner:
    """Assign human ownership to an agent."""
    agent_id: str
    owner: str
    backup_owner: str
    rationale: str

# Graph 2 — Access review tools
flag_access_violation:
    """Flag an agent's access as excessive or inappropriate."""
    agent_id: str
    violation_type: str          # excessive | unused | indirect | policy_violation
    details: str
    recommendation: str          # revoke | downgrade | flag_for_review
    affected_permissions: list[str]

approve_access:
    """Approve an agent's current access as appropriate."""
    agent_id: str
    rationale: str

report_indirect_access:
    """Report when a human gains access/entitlements through an AI agent."""
    agent_id: str
    human_identity: str
    gained_permissions: list[str]
    risk_assessment: str
```

---

## Technology Stack

| Technology | Role |
|---|---|
| **LangGraph** | Graph orchestration — `StateGraph`, `Send` API, `Command` routing, conditional edges, reducers |
| **LangChain** | Tool definitions, LLM integration, structured output |
| **Anthropic API (Claude)** | LLM for orchestration, classification, risk scoring, access review, critique |
| **LangSmith** | Tracing every decision, evaluation suites, audit trail |
| **LangGraph Platform** | Serve both graphs as API endpoints, Studio UI for visual demo |
| **Python 3.11+** | Runtime |

---

## LangGraph Patterns Used

| Pattern | How It's Used |
|---|---|
| **StateGraph + TypedDict** | `DiscoveryState` and `AccessReviewState` — typed schemas with explicit field behaviors |
| **Reducers (`operator.add`)** | `discovered_agents`, `shadow_ai_alerts`, `reviews` — parallel scanners accumulate without collision |
| **Send API** | `route_to_scanners` dispatches platform scanners in parallel with isolated payloads |
| **Dynamic orchestration** | `discovery_orchestrator` analyzes the environment and decides which scanners to spawn — could be 2, could be 5 |
| **Structured tool-calling** | `report_discovered_agent`, `flag_access_violation`, `approve_access` — typed outputs |
| **Command routing** | `select_agent` loops through the registry, picking the next unreviewed agent |
| **Critique/reflection loop** | `critique_review` validates access assessments before finalizing — retries if confidence is low |
| **Conditional edges** | Route on shadow_ai detection, review outcomes (approve vs flag vs remediate) |
| **RetryPolicy** | All LLM nodes handle transient API failures with `RetryPolicy(max_attempts=3)` |
| **Checkpointing** | `MemorySaver` for local dev, platform-managed for deployment |
| **Streaming** | `stream_mode="updates"` for real-time visibility into each node's output |

---

## Mock Data Strategy

Since we can't connect to real cloud platforms, build mock scanners that simulate realistic discovery:

### Mock Environment Config (input)
```python
MOCK_ENVIRONMENT = """
Organization: Acme Corp
Cloud Platforms:
  - AWS: 3 accounts (prod, staging, dev)
  - Azure: 1 tenant with Copilot Studio enabled
  - GCP: 1 project with Vertex AI agents
  - Salesforce: Einstein Bots deployed in Service Cloud

Known registered agents: 4
Suspected shadow AI activity: employees using unauthorized LLM tools
"""
```

### Mock Scanner Outputs
Each scanner returns realistic discovered agents for its platform:
- **AWS scanner** — finds Lambda-based agents, Bedrock agents, SageMaker endpoints acting as agents
- **Azure scanner** — finds Copilot Studio agents, Azure OpenAI deployments, Logic App AI workflows
- **GCP scanner** — finds Vertex AI agents, Cloud Functions calling LLM APIs
- **Salesforce scanner** — finds Einstein Bots, Agentforce agents, Flow-based AI automations

Include a mix of:
- Properly governed agents (registered, owned, appropriate access)
- Shadow AI (unregistered tools employees spun up)
- Over-permissioned agents (access to data they don't need)
- Agents that create indirect access paths (human gets data access through the agent)

### Mock Security Policies (for access review)
```python
MOCK_POLICIES = """
1. No AI agent may access PII data without explicit approval and a designated data steward
2. All agents must have at least one human owner and one backup owner
3. Agents with access to financial systems require quarterly access review
4. Shadow AI agents must be remediated within 48 hours of discovery
5. No agent may have write access to production databases without change management approval
6. Agents accessing customer data must log all interactions for audit
"""
```

---

## Evaluation Strategy

Use LangSmith evaluation suites to measure the system quantitatively:

### Discovery Evaluators
| Metric | What It Measures |
|---|---|
| **Detection recall** | Did the system find all agents in the mock environment? |
| **Shadow AI accuracy** | Did it correctly identify which agents are shadow AI vs registered? |
| **Classification quality** | Are risk scores and agent types accurate? |
| **Ownership accuracy** | Are owner assignments reasonable given the org structure? |

### Access Review Evaluators
| Metric | What It Measures |
|---|---|
| **Violation detection** | Did it catch all excessive/inappropriate permissions? |
| **False positive rate** | Did it flag appropriate access as violations? |
| **Indirect access detection** | Did it find human-through-agent access pathways? |
| **Remediation quality** | Are the recommended actions specific and actionable? |

---

## Project Structure

```
.
├── state.py                      # DiscoveryState, AccessReviewState, all TypedDicts
├── tools.py                      # All structured tools — report_discovered_agent, flag_access_violation, etc.
├── prompts.py                    # System prompts for orchestrator, scanners, reviewer, critique
├── mock_data.py                  # Mock environment configs, policies, expected scanner outputs
├── discovery/
│   ├── graph.py                  # Graph 1 wiring — discovery & registration
│   ├── run.py                    # Entry point with streaming output
│   └── nodes/
│       ├── orchestrator.py       # LLM-driven scanner planning + route_to_scanners (Send)
│       ├── scanners.py           # Platform scanner factory — execute_scanner with tool extraction
│       ├── classifier.py         # classify_and_enrich — risk scoring, agent typing
│       ├── ownership.py          # assign_ownership — link agents to human owners
│       └── registry.py           # register_agents — write to registry, flag shadow AI
├── access_review/
│   ├── graph.py                  # Graph 2 wiring — access review & remediation
│   ├── run.py                    # Entry point with streaming output
│   └── nodes/
│       ├── review.py             # select_agent, review_access, critique_review, retry_review
│       ├── decision.py           # approve_access, recommend_remediation
│       └── report.py             # generate_certification_report
├── evals/
│   ├── dataset.py                # Test cases with ground truth expected findings
│   ├── evaluators.py             # Custom evaluators — recall, accuracy, false positive rate
│   └── run_eval.py               # Evaluation harness
├── docs/
│   └── technical_pitch.md        # Customer-facing pitch for this system
├── langgraph.json                # LangGraph Platform config — serves both graphs
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## Implementation Order

1. **State schemas and tools** — `state.py`, `tools.py` — define the data model first
2. **Mock data** — `mock_data.py` — realistic test environment so you can run immediately
3. **Graph 1: Discovery** — orchestrator, scanners, classifier, ownership, registry
4. **Graph 1 streaming run** — `discovery/run.py` — verify it works end to end
5. **Graph 2: Access Review** — review loop, critique, remediation, certification report
6. **Graph 2 streaming run** — `access_review/run.py` — verify the full loop
7. **LangSmith tracing** — enable tracing, verify traces render correctly
8. **Evaluations** — build dataset, evaluators, run comparison
9. **LangGraph Platform** — `langgraph.json`, serve both graphs, test in Studio
10. **Polish** — README, technical pitch doc, demo script

---

## Demo Script (for the interview)

Walk through the system as if presenting to a customer:

1. **"Here's your environment"** — show the mock environment config (multi-cloud, mixed agents)
2. **"Let's discover what's out there"** — run Graph 1, show scanners fanning out in parallel
3. **"Look what we found"** — show the registry output, highlight shadow AI agents flagged in red
4. **"Every agent has an owner"** — show ownership assignments with succession planning
5. **"Now let's review access"** — run Graph 2, show the critique loop catching a bad assessment
6. **"Here's your certification report"** — audit-ready output with specific remediation actions
7. **"And here's the audit trail"** — open LangSmith, show the full trace of every decision
8. **"This is what production looks like"** — show LangGraph Platform serving it as an API

---

## Key Talking Points for the Interview

- **This is IGA for AI agents** — the same governance principles (discovery, ownership, certification, remediation) that SailPoint applies to human identities, applied to the new identity type: AI agents
- **Shadow AI is the new shadow IT** — same risk pattern, same discovery challenge, same governance solution
- **The critique loop is the quality gate** — access reviews aren't just "LLM said it's fine," they're validated through reflection before being certified
- **Every decision is traceable** — LangSmith gives you the audit trail that compliance teams need
- **It scales dynamically** — the orchestrator adapts to the environment, spawning only the scanners needed
- **Indirect access is the hidden risk** — humans gaining permissions through AI agents is the attack surface most orgs don't see yet

---

## Environment Variables

```
ANTHROPIC_API_KEY=your-api-key
LANGCHAIN_API_KEY=your-langsmith-key
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=agent-identity-security
LLM_MODEL=claude-sonnet-4-20250514
```

---

## Requirements

```
langgraph>=0.4.0
langchain>=0.3.0
langchain-anthropic>=0.3.0
langsmith>=0.2.0
python-dotenv>=1.0.0
```
