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
  ├──── Send ────┬──── Send ────┬──── Send ────┬──── Send ────┐
  ▼              ▼              ▼              ▼              ▼
execute_scanner  execute_scanner execute_scanner execute_scanner execute_scanner
(AWS)            (Azure)        (GCP)          (Salesforce)   (MCP Connector)
  │              │              │              │              │
  └──────────────┴──────────────┴──────────────┴──────────────┘
  │
  ▼
register_agents (assign unique IDs, deduplicate)
  │
  ▼
enrichment_orchestrator (analyze gaps, dynamically generate AgentSpecs)
  │                              Only assigns agents with missing fields
  │
  ├──── Send ────┬──── Send ────┬──── Send ────┐
  ▼              ▼              ▼              ▼
execute_         execute_       execute_       (however many the
enrichment       enrichment     enrichment      orchestrator decides)
  │              │              │
  └──────────────┴──────────────┘
  │
  ▼
critique_enrichments (validate updates — are classifications accurate?)
  │
  ├── rejected → execute_enrichment (retry with feedback, max 2 retries)
  └── approved ↓
  │
  ▼
merge_enrichments (apply approved updates to registry by agent ID)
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

**Single source of truth** — All agents are defined in `data_sources/agents.py` with whatever fields the platform provides. Some come back complete, others sparse. Additional agents can be pulled from external MCP servers at runtime.

**Deterministic gap analysis + sanity checks + LLM intelligence** — Python logic determines which agents need enrichment (no missed agents) and validates pre-filled scanner data against the agent's own metadata (no blind trust of platform-reported values). The LLM orchestrator generates specialist prompts and can add agents for value review. Three layers: precision from code, validation from rules, judgment from AI.

**Structured tool-calling** — Agents report findings via typed tools (e.g., `report_discovered_agent`, `flag_policy_violation`). Structured data is extracted directly from tool calls — no JSON parsing from free text.

**Two-tier discovery** — Scanners check both explicit agent services (Bedrock, Copilot Studio) and implicit signals (Lambda functions with LLM API keys). The system casts a wide net, then filters false positives during enrichment.

**MCP as a data source** — The scanner can connect to external MCP servers as a client, pulling agents from corporate platforms in real time. Same pipeline, live data.

**Per-field critique loop** — Enrichment updates are validated field-by-field before merging. Correct fields merge immediately; only rejected fields get re-enriched with feedback. Critique log tracks every rejection for manual review.

**Option A state management** — Enrichment updates accumulate in a list via `operator.add`, then a merge node applies approved updates to the registry by agent ID. This preserves a full audit trail of what each specialist wrote.

**Governance checklist** — A static list of required fields defines what "good standing" means. The enrichment orchestrator only spins up specialists for agents with gaps.

## Project Structure

```
.
├── state.py                          # State schemas: DiscoveryState, AccessReviewState, all TypedDicts
├── tools.py                          # Action tools (scanner, enrichment, review) + reporting tools
├── prompts.py                        # System prompts for 3 orchestrators + background context
├── run.py                            # Full pipeline — runs both graphs end to end
├── config/
│   └── environment.py                # Graph inputs (environment config, team directory, policies)
├── data_sources/
│   ├── agents.py                     # Agent definitions — single source of truth for all agents
│   ├── scanners.py                   # Scanner tool responses (reads from agents.py by platform)
│   ├── mcp_connector.py              # Live MCP client — pulls agents from external MCP servers
│   ├── enrichment.py                 # Reference data (agent inventory, deployment records)
│   └── review.py                     # Reference data (invokers, invoker permissions)
├── discovery/
│   ├── graph.py                      # Graph 1 wiring — nodes, edges, Send fan-out, critique loop
│   ├── run.py                        # Entry point with streaming output
│   └── nodes/
│       ├── orchestrator.py           # discovery_orchestrator + route_to_scanners
│       ├── scanners.py               # execute_scanner (tool-call loop)
│       ├── registry.py               # register_agents (multi-key dedup + ID assignment)
│       ├── enrichment.py             # enrichment_orchestrator + route + execute + critique + merge
│       └── summarize.py              # Final scan summary
├── access_review/
│   ├── graph.py                      # Graph 2 wiring — nodes, edges, Send fan-out
│   ├── run.py                        # Entry point with streaming output
│   └── nodes/
│       ├── review.py                 # review_orchestrator + route + execute
│       └── report.py                 # generate_certification_report
├── mcp_server/
│   ├── server.py                     # Main MCP server — stdio transport
│   ├── tools.py                      # 5 MCP tools (discovery, review, registry queries, update)
│   ├── resources.py                  # 4 MCP resources (registry, policies, directory, checklist)
│   ├── prompts.py                    # 3 MCP prompts (risk analysis, executive summary, remediation)
│   └── types.py                      # ToolDefinition, ResourceDefinition, PromptDefinition
├── evals/
│   ├── dataset.py                    # Test cases with ground truth
│   ├── evaluators.py                 # Custom evaluators (recall, accuracy, false positive rate)
│   └── run_eval.py                   # Evaluation harness
├── docs/
│   ├── architecture_journey.md       # Design decisions and tradeoffs
│   ├── mcp_guide.md                  # MCP walkthrough with screenshots
│   ├── test_results.md               # Enrichment test results log
│   └── original_blueprint.md         # Original project blueprint (historical)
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
| Reducers (operator.add) | raw_findings, enrichment_updates, review_findings, approved_updates accumulate from parallel agents |
| Send API | Scanner, enrichment, and review fan-out — orchestrator decides how many agents to spawn |
| Dynamic orchestration | LLM generates AgentSpecs with name, role, system_prompt, tools, and agent batch |
| Deterministic + LLM | Python gap analysis guarantees coverage, LLM adds intelligence layer |
| Structured tool-calling | report_discovered_agent, classify_agent, flag_policy_violation, etc. |
| Per-field critique loop | Validates enrichment field-by-field, retries only rejected fields |
| MCP client integration | Scanner connects to external MCP servers to pull live agent data |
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

8 static agents + 2 live agents from MCP connector + 1 false positive:

| Agent | Source | Scenario |
|---|---|---|
| hr-benefits-assistant | AWS Bedrock | Clean, governed, all fields filled |
| customer-churn-predictor | AWS Lambda | Shadow AI, rogue function with OpenAI key, mostly empty |
| data-pipeline-processor | AWS SageMaker | Has classification, missing ownership |
| pdf-thumbnail-generator | AWS Lambda | False positive — utility script, not an agent |
| it-helpdesk-copilot | Azure Copilot Studio | Has ownership, missing classification |
| contract-summarizer | Azure Logic App | Shadow AI, sparse, no owner |
| customer-support-bot | GCP Vertex AI | Fully governed, indirect access risk |
| case-routing-bot | Salesforce Einstein | Has classification + ownership, missing shadow_ai |
| invoice-processor | MCP Connector | Has most fields, missing risk_score and shadow_ai |
| candidate-screener | MCP Connector | Shadow AI candidate — 7 of 8 fields blank |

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

### External Platform Connector

The system can also pull agents from external MCP servers — simulating a real platform connector:

![External MCP — List Agents](docs/screenshots/08_external_mcp_list.png)

![External MCP — Governance Check](docs/screenshots/09_external_mcp_governance.png)

### Full Governance — 10/10 Agents

![10/10 Fully Governed](docs/screenshots/10_full_governance.png)

### LangGraph Studio

![LangGraph Studio — Discovery Graph](docs/screenshots/11_langgraph_studio.png)

See [docs/mcp_guide.md](docs/mcp_guide.md) for the full walkthrough.
