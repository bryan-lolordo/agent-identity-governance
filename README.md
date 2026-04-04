# Agent Identity Security

Identity Governance and Administration (IGA) for AI agents. Built with LangGraph.

This system applies the same governance principles that SailPoint uses for human identities — discovery, ownership, certification, remediation — to AI agents deployed across multi-cloud environments.

## What It Does

**The problem:** Organizations are deploying AI agents across AWS, Azure, GCP, and Salesforce. Many are unregistered, unmonitored, and over-permissioned. Security teams don't know what's out there, who owns it, or what it can access.

**This system:**

1. **Discovers** AI agents across cloud platforms — both explicit (Bedrock agents, Copilot Studio) and implicit (Lambda functions calling LLM APIs)
2. **Registers** each agent with a unique identity and assesses governance completeness
3. **Enriches** agents missing critical metadata — classification, ownership, shadow AI assessment
4. **Reviews** every agent's access against security policies, flags violations, and detects indirect access paths where humans gain elevated permissions through AI agents
5. **Certifies** the results in an audit-ready report with prioritized remediation recommendations

## Architecture

Two LangGraph graphs, each using dynamic orchestrator-driven fan-out via the Send API.

### Graph 1: Discovery & Enrichment

```
START
  │
  ▼
discovery_orchestrator (LLM analyzes environment, generates scanner AgentSpecs)
  │
  ├──── Send ────┬──── Send ────┬──── Send ────┐
  ▼              ▼              ▼              ▼
execute_scanner  execute_scanner execute_scanner execute_scanner
(AWS)            (Azure)        (GCP)          (Salesforce)
  │              │              │              │
  └──────────────┴──────────────┴──────────────┘
  │
  ▼
register_agents (assign unique IDs, deduplicate)
  │
  ▼
enrichment_orchestrator (analyze gaps, dynamically generate AgentSpecs)
  │
  ├──── Send ────┬──── Send ────┬──── Send ────┐
  ▼              ▼              ▼              ▼
execute_         execute_       execute_       (however many the
enrichment       enrichment     enrichment      orchestrator decides)
  │              │              │
  └──────────────┴──────────────┘
  │
  ▼
merge_enrichments (apply updates to registry by agent ID)
  │
  ▼
summarize
  │
  ▼
END
```

### Graph 2: Access Review & Certification

```
START
  │
  ▼
review_orchestrator (LLM analyzes registry + policies, dynamically generates reviewer AgentSpecs)
  │
  ├──── Send ────┬──── Send ────┬──── Send ────┐
  ▼              ▼              ▼              ▼
execute_         execute_       execute_       (however many the
reviewer         reviewer       reviewer        orchestrator decides)
  │              │              │
  └──────────────┴──────────────┘
  │
  ▼
generate_certification_report
  │
  ▼
END
```

## Key Design Decisions

**Dynamic orchestration** — Orchestrators are LLM-driven. They analyze the input and decide which agents to spawn, how many, and with what instructions. No hardcoded pipeline.

**Structured tool-calling** — Agents report findings via typed tools (e.g., `report_discovered_agent`, `flag_policy_violation`). Structured data is extracted directly from tool calls — no JSON parsing from free text.

**Two-tier discovery** — Scanners check both explicit agent services (Bedrock, Copilot Studio) and implicit signals (Lambda functions with LLM API keys). The system casts a wide net, then filters false positives during enrichment.

**Option A state management** — Enrichment updates accumulate in a list via `operator.add`, then a merge node applies them to the registry by agent ID. This preserves a full audit trail of what each specialist wrote.

**Governance checklist** — A static list of required fields defines what "good standing" means. The enrichment orchestrator only spins up specialists for agents with gaps.

## Project Structure

```
.
├── state.py                          # State schemas: DiscoveryState, AccessReviewState, all TypedDicts
├── tools.py                          # Action tools (scanner, enrichment, review) + reporting tools
├── prompts.py                        # System prompts for 3 orchestrators + background context
├── data_sources/
│   ├── environment.py                # Environment config, team directory, security policies
│   ├── scanners.py                   # Scanner tool responses (per platform)
│   ├── enrichment.py                 # Enrichment tool responses (inventory, deployment records)
│   └── review.py                     # Review tool responses (invokers, invoker permissions)
├── discovery/
│   ├── graph.py                      # Graph 1 wiring — nodes, edges, Send fan-out
│   ├── run.py                        # Entry point with streaming output
│   └── nodes/
│       ├── orchestrator.py           # discovery_orchestrator + route_to_scanners
│       ├── scanners.py               # execute_scanner (tool-call loop)
│       ├── registry.py               # register_agents (dedup + ID assignment)
│       ├── enrichment.py             # enrichment_orchestrator + route + execute + merge
│       └── summarize.py              # Final scan summary
├── access_review/
│   ├── graph.py                      # Graph 2 wiring — nodes, edges, Send fan-out
│   ├── run.py                        # Entry point with streaming output
│   └── nodes/
│       ├── review.py                 # review_orchestrator + route + execute
│       └── report.py                 # generate_certification_report
├── evals/
│   ├── dataset.py                    # Test cases with ground truth
│   ├── evaluators.py                 # Custom evaluators (recall, accuracy, false positive rate)
│   └── run_eval.py                   # Evaluation harness
├── docs/
│   └── technical_pitch.md            # Customer-facing pitch
├── langgraph.json                    # LangGraph Platform config
└── requirements.txt
```

## Use Cases

| Use Case | Where It Happens |
|---|---|
| Shadow AI Discovery | Graph 1, Phase 1 — scanners find unregistered agents |
| Agent Registry & Onboarding | Graph 1, Phase 2 — unique ID assignment |
| Ownership Assignment | Graph 1, Phase 3 — enrichment specialist |
| Access Certification | Graph 2 — full access review against policies |

## LangGraph Patterns Used

| Pattern | How It's Used |
|---|---|
| StateGraph + TypedDict | Typed state schemas with explicit field behaviors |
| Reducers (operator.add) | raw_findings, enrichment_updates, review_findings accumulate from parallel agents |
| Send API | Scanner, enrichment, and review fan-out — orchestrator decides how many agents to spawn |
| Dynamic orchestration | LLM generates AgentSpecs with name, role, system_prompt, tools, and agent batch |
| Structured tool-calling | report_discovered_agent, classify_agent, flag_policy_violation, etc. |
| Conditional edges | Skip enrichment if all agents are already complete |
| RetryPolicy | All LLM nodes handle transient API failures with max 3 attempts |
| Checkpointing | MemorySaver for local dev, platform-managed for deployment |

## Setup

```bash
pip install -r requirements.txt
```

```
# .env
ANTHROPIC_API_KEY=your-api-key
LANGCHAIN_API_KEY=your-langsmith-key
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=agent-identity-security
LLM_MODEL=claude-sonnet-4-20250514
```

## Scenarios

The data sources include 9 AI agents + 2 false positives designed to test every use case:

| Agent | Platform | Scenario |
|---|---|---|
| hr-benefits-assistant | AWS Bedrock | Clean, governed, low risk |
| customer-churn-predictor | AWS Lambda | Shadow AI, rogue function with OpenAI key |
| data-pipeline-processor | AWS SageMaker | PII access without data steward |
| it-helpdesk-copilot | Azure Copilot Studio | Governed but over-permissioned (HR data access) |
| contract-summarizer | Azure Logic App | Shadow AI, no owner, no approval |
| customer-support-bot | GCP Vertex AI | Indirect access — 50 reps gain billing data access |
| case-routing-bot | Salesforce Einstein | Over-permissioned + policy violations |
| pdf-thumbnail-generator | AWS Lambda | False positive — utility script, not an agent |

## MCP Server

The system is also exposed as an MCP server for conversational interaction through Claude Desktop.

**Tools:**
| Tool | What it does |
|---|---|
| `run_discovery` | Run the full discovery & enrichment pipeline |
| `run_access_review` | Run access review against the registry |
| `get_agent` | Look up a specific agent by ID |
| `get_governance_status` | Check which agents have governance gaps |
| `update_agent` | Update fields on an agent (owner, risk_score, etc.) |

**Resources:** Agent registry, security policies, team directory, governance checklist

**Prompts:** Agent risk analysis, executive summary, remediation plan

See [docs/mcp_guide.md](docs/mcp_guide.md) for a full walkthrough with screenshots.

### MCP in Action

![Governance Status](docs/screenshots/01_governance_status.png)

![Agent Investigation](docs/screenshots/02_agent_investigation.png)

![Classify and Assign](docs/screenshots/04_classify_and_assign.png)

![Executive Summary](docs/screenshots/07_executive_summary.png)

See [docs/mcp_guide.md](docs/mcp_guide.md) for the full walkthrough.
