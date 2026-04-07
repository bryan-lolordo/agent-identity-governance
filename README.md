# Agent Identity Security

Identity Governance and Administration (IGA) for AI agents. Built with LangGraph.

This system applies the same governance principles that SailPoint uses for human identities — discovery, ownership, certification, remediation — to AI agents deployed across multi-cloud environments.

## What It Does

**The problem:** Organizations are deploying AI agents across AWS, Azure, GCP, and Salesforce. Many are unregistered, unmonitored, and over-permissioned. Security teams don't know what's out there, who owns it, or what it can access.

**This system:**

1. **Discovers** AI agents across cloud platforms — both explicit (Bedrock agents, Copilot Studio) and implicit (Lambda functions calling LLM APIs). Flags shadow AI deployed outside corporate IT.
2. **Registers** each agent with a unique identity, sets `lifecycle_stage = active`, and assesses governance completeness against an 11-field checklist
3. **Validates** pre-filled scanner data with deterministic sanity checks — catches mismatches like low risk scores on agents with PII access, or shadow_ai marked False despite personal API keys in metadata
4. **Enriches** agents missing critical metadata — classification, ownership, shadow AI assessment, access mode, credential type — with a per-field critique loop that rejects bad fills
5. **Reviews** every agent's access against 11 security policies including JIT access enforcement, separation of duties, credential expiration, and indirect access paths where humans gain elevated permissions through AI agents
6. **Certifies** the results in an audit-ready report with prioritized remediation recommendations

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
register_agents (assign unique IDs, deduplicate, set lifecycle_stage = active)
  │
  ▼
enrichment_orchestrator
  │  Layer 1 — Deterministic gap analysis (missing fields + sanity checks on pre-filled data)
  │  Layer 2 — LLM generates specialist prompts, can add agents for value review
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
review_orchestrator (LLM analyzes registry + 11 policies, dynamically generates reviewer AgentSpecs)
  │
  ├──── Send ────┬──── Send ────┬──── Send ────┐
  ▼              ▼              ▼              ▼
execute_         execute_       execute_       (however many the
reviewer         reviewer       reviewer        orchestrator decides)
  │              │              │
  └──────────────┴──────────────┘
  │
  ▼
generate_certification_report (certify / certify with exceptions / do not certify)
  │
  ▼
END
```

## Key Design Decisions

**Dynamic orchestration** — Orchestrators are LLM-driven. They analyze the input and decide which agents to spawn, how many, and with what instructions. No hardcoded pipeline.

**Single source of truth** — All agents are defined in `data_sources/agents.py` with whatever fields the platform provides. Some come back complete, others sparse. Additional agents can be pulled from external MCP servers at runtime.

**Deterministic gap analysis + sanity checks + LLM intelligence** — Python logic determines which agents need enrichment (no missed agents) and validates pre-filled data against the agent's own metadata (no blind trust of scanner output). The LLM orchestrator generates specialist prompts and can add agents for value review. Three layers: precision from code, validation from rules, judgment from AI.

**Structured tool-calling** — Agents report findings via typed tools (e.g., `report_discovered_agent`, `flag_policy_violation`). Structured data is extracted directly from tool calls — no JSON parsing from free text.

**Two-tier discovery** — Scanners check both explicit agent services (Bedrock, Copilot Studio) and implicit signals (Lambda functions with LLM API keys). The system casts a wide net, then filters false positives during enrichment.

**MCP as a data source** — The scanner can connect to external MCP servers as a client, pulling agents from corporate platforms in real time. Same pipeline, live data.

**Per-field critique loop** — Enrichment updates are validated field-by-field before merging. Correct fields merge immediately; only rejected fields get re-enriched with feedback. Critique log tracks every rejection for manual review.

**Option A state management** — Enrichment updates accumulate in a list via `operator.add`, then a merge node applies approved updates to the registry by agent ID. This preserves a full audit trail of what each specialist wrote.

**NHI governance fields** — Each agent tracks `access_mode` (standing vs JIT), `lifecycle_stage` (active → under_review → deprovisioning → retired), `credential_type` (api_key, oauth_token, service_account, iam_role), and `credential_expires`. These model the full non-human identity lifecycle.

**11 security policies** — Policies cover PII access, ownership requirements, quarterly review cadence, shadow AI remediation, production write access, audit logging, credential governance, data sensitivity classification, JIT access enforcement, separation of duties, and credential expiration.

## Governance Checklist

11 fields must be filled for an agent to be in "good standing":

| Field | Values | Set by |
|---|---|---|
| `agent_name` | Human-readable name | Scanner or enrichment |
| `description` | What the agent does | Scanner or enrichment |
| `agent_type` | autonomous / copilot / workflow / script | Enrichment classifier |
| `data_sensitivity` | public / internal / confidential / restricted | Enrichment specialist |
| `risk_score` | low / medium / high / critical | Enrichment specialist |
| `shadow_ai` | true / false | Scanner or enrichment |
| `owner` | Primary human owner | Enrichment ownership assigner |
| `backup_owner` | Secondary owner | Enrichment ownership assigner |
| `department` | Owning department | Enrichment ownership assigner |
| `access_mode` | standing / jit / unknown | Scanner or enrichment |
| `credential_type` | api_key / oauth_token / service_account / iam_role / unknown | Scanner or enrichment |

Additional tracked fields (not in checklist): `lifecycle_stage`, `credential_expires`, `ownership_confidence`

## Sanity Checks on Pre-filled Data

Deterministic Python rules validate scanner-provided values before enrichment:

| Rule | What it catches |
|---|---|
| Sensitivity too low | `data_sensitivity: "internal"` but `data_access` contains PII/financial/billing data |
| Risk too low | `risk_score: "low"` but agent has write permissions or sensitive data access |
| Shadow AI mislabeled | `shadow_ai: False` but metadata contains personal API keys (OPENAI_API_KEY, etc.) |
| Audit logging gap | Accesses sensitive data but `audit_logging: False` in raw_metadata |

Flagged agents get added to the enrichment queue with the specific reason, so specialists know what to re-evaluate.

## Security Policies

| # | Policy | IAM Concept |
|---|---|---|
| 1 | No PII access without approval + data steward | Data access governance |
| 2 | All agents need owner + backup owner | Ownership accountability |
| 3 | Financial system agents need quarterly review | Access certification cadence |
| 4 | Shadow AI remediated within 48 hours | NHI discovery & response |
| 5 | No prod DB writes without change management | Least privilege |
| 6 | Customer data agents must log interactions | Audit trail |
| 7 | No personal API keys — corporate accounts only | Credential governance |
| 8 | Restricted data agents need proper classification | Data sensitivity alignment |
| 9 | Restricted/confidential data agents should use JIT access, not standing | JIT access enforcement |
| 10 | No read AND write access to financial systems | Separation of duties |
| 11 | Credentials must have expiration date | Credential lifecycle governance |

## Project Structure

```
.
├── state.py                          # State schemas: DiscoveryState, AccessReviewState, all TypedDicts
├── tools.py                          # Action tools (scanner, enrichment, review) + reporting tools
├── prompts.py                        # System prompts for 3 orchestrators + background context
├── demo.py                           # Stakeholder demo script — NHI identity profile + governance status
├── run.py                            # Full pipeline — runs both graphs end to end
├── config/
│   └── environment.py                # Graph inputs (environment config, team directory, 11 policies)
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
│       ├── registry.py               # register_agents (multi-key dedup + ID assignment + lifecycle)
│       ├── enrichment.py             # enrichment_orchestrator + sanity checks + execute + critique + merge
│       └── summarize.py              # Final scan summary
├── access_review/
│   ├── graph.py                      # Graph 2 wiring — nodes, edges, Send fan-out
│   ├── run.py                        # Entry point with streaming output
│   └── nodes/
│       ├── review.py                 # review_orchestrator + route + execute (NHI fields in context)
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
│   ├── system_overview.md            # Full walkthrough mapped to SailPoint products + IAM terms
│   ├── architecture_journey.md       # Design decisions and tradeoffs
│   ├── mcp_guide.md                  # MCP walkthrough with screenshots
│   ├── test_results.md               # Enrichment test results log
│   └── original_blueprint.md         # Original project blueprint (historical)
├── langgraph.json                    # LangGraph Platform config
└── requirements.txt
```

## Use Cases

| Use Case | Where It Happens | IAM Concept |
|---|---|---|
| Shadow AI Discovery | Graph 1, Phase 1 — scanners flag suspicious agents | NHI, SARAH |
| Agent Registry & Onboarding | Graph 1, Phase 2 — unique ID + lifecycle_stage | Lifecycle management, Workload identity |
| Pre-filled Data Validation | Graph 1, Phase 3 — deterministic sanity checks | IGA (trust but verify) |
| Ownership Assignment | Graph 1, Phase 3 — enrichment specialist | Ownership, Orphaned account prevention |
| JIT Access Classification | Graph 1, Phase 3 — access_mode enrichment | JIT access, Zero standing privilege |
| Access Certification | Graph 2 — full review against 11 policies | Access certification, IGA |
| Over-permission Detection | Graph 2 — permission reviewer | Least privilege, Entitlement right-sizing |
| Indirect Access Detection | Graph 2 — traces human→agent→permission chains | Blast radius, Privilege escalation |
| Credential Governance | Graph 2 — flags non-expiring credentials | NHI credential management |
| SoD Enforcement | Graph 2 — flags read+write on financial systems | Separation of duties |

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

## LangGraph Patterns Used

| Pattern | How It's Used |
|---|---|
| StateGraph + TypedDict | Typed state schemas with explicit field behaviors |
| Reducers (operator.add) | raw_findings, enrichment_updates, review_findings, approved_updates accumulate from parallel agents |
| Send API | Scanner, enrichment, and review fan-out — orchestrator decides how many agents to spawn |
| Dynamic orchestration | LLM generates AgentSpecs with name, role, system_prompt, tools, and agent batch |
| Deterministic + LLM | Python gap analysis + sanity checks guarantee coverage, LLM adds intelligence layer |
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
