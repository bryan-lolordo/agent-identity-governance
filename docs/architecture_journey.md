# Architecture Journey — How We Got Here

This documents the thought process, decisions, and tradeoffs behind the Agent Identity Security system. Built through collaborative design conversation, not top-down blueprint.

---

## Starting Point

The project started from a blueprint MD file that scaffolded a basic structure — state schemas, stub files, a project layout. But the schemas and flow hadn't been pressure-tested against actual use cases. We went back to square one and walked through each use case asking: *what data flows where, and why?*

---

## Use Case 1: Shadow AI Discovery

### What does "shadow AI" actually mean?

First decision: shadow AI has **two dimensions**, not one.

- **Unknown agents** — not in any existing inventory
- **Ungoverned agents** — might be known but missing critical governance (no owner, no classification)

This meant the system needs to check both "is this agent in our inventory?" AND "does it have the right governance metadata?"

### What are we scanning for?

We identified two tiers of discovery:

| Tier | What it finds | Metadata quality |
|---|---|---|
| **Tier 1 — Explicit** | Bedrock agents, Copilot Studio, Agentforce | Rich — name, description, permissions, model config |
| **Tier 2 — Implicit** | Lambda with an LLM API key, Cloud Function calling Anthropic API | Sparse — maybe just a function name and an ARN |

**Key decision: Cast a wide net.** Tier 2 findings might not even be agents — they could be simple scripts that happen to call an LLM API. But it's better to over-discover and filter later than to miss shadow AI. This is the core SailPoint value prop: "You think you have 5 agents. We found 17."

This led to having two reporting tools for scanners:
- `report_discovered_agent` — confirmed agent finding
- `flag_suspicious_activity` — something looks AI-related but unconfirmed

### False positives by design

We deliberately planted 2 false positives in the data:
- `pdf-thumbnail-generator` — Lambda with OpenAI key, but just does one OCR call
- `slack-standup-reminder` — Lambda with OpenAI key, but just generates a motivational quote

These test whether the system can distinguish real agents from scripts that happen to use an LLM.

---

## Use Case 2: Agent Registry & Onboarding

### Why unique IDs matter

In the first design, the enrichment phase was going to work on agents by name. But names aren't reliable — a rogue Lambda might not have one, and two agents on different platforms could share a name.

**Decision: Registry node assigns unique IDs (AIS-00001, AIS-00002, ...) before any enrichment happens.** This is the "onboarding" moment. Every downstream operation references agents by ID.

### Raw findings vs registered agents

The original state had one type (`DiscoveredAgent`) doing double duty as both the scanner output and the final registry entry. We split this into:

- `RawFinding` — what the scanner reports (mostly optional fields)
- `RegisteredAgent` — after registry stamps an ID (enrichment fields start as None)

A rogue Lambda's `RawFinding` might only have `platform`, `discovered_by`, and `raw_metadata`. A Bedrock agent's finding comes back with name, description, permissions. Both are valid — the schema handles varying completeness.

---

## Use Case 3: Ownership Assignment

### How does the system assign owners?

The ownership specialist uses a **team directory** — a mapping of departments to people and platform ownership. Matching signals:

- Platform account → which team owns that account
- Tags/metadata → department hints
- `created_by` field → who deployed it

For rogue agents with minimal metadata, ownership is assigned based on the cloud account with `ownership_confidence: "low"`. If truly unassignable, it gets flagged for manual triage.

### Backup owners and succession planning

Every agent gets both a primary and backup owner. Simple rule: backup is a different person from the same team. If the team has only one person, backup is their manager. This is succession planning — if Jane leaves, someone still owns the agent.

---

## Use Case 4: Access Certification

### Review ALL agents, not just flagged ones

Even "known good" agents can drift. The HR bot was fine 6 months ago, but someone added financial data access last week. Access certification means verifying that appropriate access is STILL appropriate. This is an audit, not just incident response.

### Indirect access — the hidden risk

The biggest SailPoint story: humans gaining elevated permissions through AI agents. A support rep can't access customer billing data directly. But the support bot they use has full read access to billing records. The rep effectively gains financial data access through the agent.

Detecting this requires knowing:
1. What the agent can access (from the registry)
2. Who can invoke the agent (from `invokers` metadata)
3. What those people can access directly (from invoker permissions)

If the agent has broader access than its invokers, that's an indirect access path.

---

## Architecture Decision: Two Phases of Fan-Out

### The 100-agent problem

Early design had one enrichment agent per discovered agent. But if you find 100 agents, spinning up 100 LLM calls isn't realistic. 

**Decision: Specialized agents working on batches.** The orchestrator groups gaps by type:
- 30 agents missing ownership → ownership specialist gets a batch of 30
- 10 missing classification → classifier gets a batch of 10
- 15 needing shadow AI assessment → shadow AI assessor gets a batch of 15

Each specialist is an expert at one thing and processes its whole batch, calling a reporting tool once per agent.

### Two fan-out phases in one graph

Graph 1 has two fan-out moments:
1. **Discovery fan-out** — orchestrator spawns scanners (one per platform)
2. **Enrichment fan-out** — orchestrator spawns specialists (based on gaps found)

Both use the same Send API pattern from LangGraph. The completeness check between them determines whether enrichment is even needed — if all agents came back complete from scanners, Phase 3 is skipped entirely.

---

## State Management: Option A vs Option B

### The merge problem

Enrichment specialists run in parallel and update the same registry. How do updates merge without collisions?

**Option A: List + merge node** — specialists write updates to an `enrichment_updates` list via `operator.add`. A merge node applies them to the registry by agent ID afterward.

**Option B: Dict registry + custom reducer** — registry is a dict keyed by agent ID. A custom reducer merges updates automatically.

**We chose Option A.** Reasoning:

- **Debuggable** — if two specialists write conflicting values for the same field, you can see both writes in the list and figure out who was wrong
- **Option B fails silently** — the reducer picks a winner and you never know there was a conflict
- **Proven pattern** — matches the `operator.add` approach from the V2 code review project

The tradeoff: Option A requires an extra merge node. But that node is pure Python (no LLM), so it's fast and reliable.

### Reducer choices explained

| Reducer | Used on | Why |
|---|---|---|
| `operator.add` | `raw_findings`, `enrichment_updates`, `review_findings` | Parallel agents each return a list — append them all together |
| `take_last` | `scanner_plan`, `enrichment_plan`, `review_plan` | Only one orchestrator writes, overwrite is fine |
| *(none)* | `registry`, `scan_summary`, `certification_report` | Sequential writes only — no reducer needed |

---

## Dynamic Orchestration: AgentSpec Pattern

### Templates vs full intelligence

Three options for how the orchestrator spawns agents:

**Option A (chose this): Full AgentSpec** — orchestrator generates name, role, system prompt, tools, and batch for each agent. Maximum intelligence.

**Option B: Predefined templates** — orchestrator picks from fixed specialist types. More predictable but less flexible.

**Option C: Hybrid** — templates with optional overrides.

**We chose Option A** because the whole point is demonstrating that the orchestrator is smart enough to assess the situation and make decisions. Constraining it with templates undercuts that story. The safety net: the orchestrator can pick which tools each agent gets, but it can't invent new tools. Actions are bounded even if strategy is open.

This is the same pattern as the V2 code review project's `deep_supervisor`.

---

## Tool Design: Action Tools vs Reporting Tools

### Two types of tools (from V2 lesson)

In the V1 code review project, agents returned findings as JSON embedded in free text. Parsing was fragile. In V2, agents called a typed `report_finding` tool — structured data extracted directly from the tool call.

Same pattern here:

- **Action tools** — what agents use to do work (scan platforms, look up data). 24 total across platforms.
- **Reporting tools** — how agents communicate results back. 9 total. LangGraph extracts structured data from these calls.

Each specialist gets both: action tools for investigation, reporting tools for output.

### Tool-call loop

Scanners and enrichment agents run in a **tool-call loop** (not single-shot):
1. LLM calls an action tool (e.g., `scan_bedrock_agents`)
2. Node returns data from the data source
3. LLM analyzes results, calls more action tools or reporting tools
4. Loop continues until LLM sends `end_turn`
5. Node extracts structured findings from all reporting tool calls

This lets the LLM make multiple investigation steps before reporting — closer to how a real security analyst would work.

---

## Governance Checklist: Static vs Dynamic

**Decision: Static checklist.** A dynamic checklist that varies by org or policy would be more realistic but adds significant complexity — the enrichment orchestrator would need to understand policy-specific requirements.

The static checklist (11 required fields — the original 9 plus `access_mode` and `credential_type` for NHI governance) is sufficient for the demo and keeps the gap analysis deterministic. Additional fields like `lifecycle_stage` and `credential_expires` are tracked but not in the checklist. In production, this could be driven by policy configuration.

---

## Error Handling: Three-Tier Approach

### Rate limits taught us the most

The first run hit Anthropic's 30K input tokens/minute rate limit hard. Three enrichment specialists running in parallel, each sending large prompts. The system crashed.

**Evolution of handling:**

1. First attempt: re-raise `RateLimitError` for LangGraph's RetryPolicy → made it worse (retried the whole node, sending even more requests)
2. Second attempt: break out of the loop on rate limit → works but loses progress mid-loop
3. Final approach: let the Anthropic SDK handle rate limit retries internally (it backs off automatically), only break if it exhausts its own retries

**Production fix: right-size prompts.** Each specialist now only receives the agents in its batch and the context it needs. The ownership agent gets the team directory. The classifier doesn't. This reduces token usage per call significantly.

### The three tiers

1. **Transient errors** (timeout, connection) → re-raise for LangGraph RetryPolicy (retries whole node)
2. **Rate limits** → let Anthropic SDK retry internally, break loop if exhausted (preserves partial results)
3. **Permanent API errors** → return gracefully with empty/partial results (graph continues)

---

## MCP Server: Exposing the System

### Why MCP?

The graphs produce valuable data (registry, findings, reports) that a user might want to interact with conversationally through Claude Desktop. MCP exposes the system as tools, resources, and prompts.

### Naming conflict lesson

Our `mcp/` folder conflicted with the installed `mcp` Python package. When `server.py` imported `from mcp.server import Server`, Python found our local `mcp/server.py` instead. Renamed to `mcp_server/`.

### Tools vs Resources

- **Tools** = actions (run discovery, update an agent) — things that change state
- **Resources** = read-only data (registry, policies) — things Claude can reference without invoking
- **Prompts** = templates (risk analysis, remediation plan) — reusable starting points for analysis

---

## Data Source Design

### Mock → Production path

Originally called `mock_data.py`. Renamed to `data_sources/` because:
1. The naming should reflect what it *does* (provides data for tool calls) not how it's implemented
2. In production, you'd swap the data source from static dicts to real API calls
3. The node code (`_resolve_tool_call`) doesn't change — only the import source changes

Organized by phase: `environment.py`, `scanners.py`, `enrichment.py`, `review.py`.

---

## Deterministic Gap Analysis + LLM Orchestrator

### The problem with pure LLM assignment

We discovered through testing that the LLM orchestrator was misassigning agents to specialists. When given a list of 7 agents with various missing fields, it would:
- Assign AIS-00007 (already complete) to the shadow AI assessor
- Miss AIS-00004 and AIS-00008 (which actually needed shadow AI assessment)
- Count "4 agents need shadow AI" when the correct count was 5

The gap data in the prompt was correct — the LLM just didn't parse it accurately. This is a fundamental LLM weakness: it's bad at deterministic counting and field-matching across a list.

### The question that changed the approach

"Should an LLM be invoked, or should Python review the fields and categorize them based on field logic?"

The answer: **both**. Each does what it's good at.

### Two-layer enrichment planning

**Layer 1 — Python (deterministic):**
```python
def _deterministic_gap_analysis(registry, checklist):
    # Check every agent, every field against None
    # Produces exact assignments — zero mistakes
    # classifier: [AIS-00003, AIS-00004]
    # ownership: [AIS-00002, AIS-00003, AIS-00004, AIS-00006]
    # shadow_ai: [AIS-00004, AIS-00005, AIS-00006, AIS-00008]
```

**Layer 2 — LLM (intelligence):**
- Receives the deterministic assignments as mandatory minimums
- Generates AgentSpec with system prompts, tools, and context
- Can ADD agents to batches (e.g., "AIS-00001 says shadow_ai: False but the metadata looks suspicious")
- Cannot REMOVE agents from the deterministic lists

**Safety net — Python (verification):**
After the LLM returns its plan, Python verifies all deterministic agents are included. If the LLM dropped any, they get patched back in. If the LLM didn't create a specialist type at all, a minimal one gets created automatically.

### Why this is better

- **Deterministic operations stay deterministic.** Checking if a field is `None` doesn't need an LLM. It's like using `=COUNT()` instead of asking someone to count spreadsheet rows.
- **LLM focuses on judgment.** Questioning whether a pre-filled value is actually correct IS an LLM task — it requires reasoning about metadata, context, and domain knowledge.
- **Shows architectural maturity.** "We know where AI adds value and where it doesn't" is a stronger demo than "we let the LLM do everything."

### But what if pre-filled fields are wrong?

This was the key insight that justified keeping the LLM in the loop. If `shadow_ai: False` is set but actually wrong, pure Python would skip it because the field isn't `None`. The LLM can question values that look suspicious based on metadata — "this agent has no change management record and uses a personal API key, are we sure it's not shadow AI?"

**Update: We added deterministic sanity checks** (`_deterministic_sanity_checks`) as a second pass in the gap analysis. These are Python rules that validate pre-filled values against the agent's own data — catching mismatches like `data_sensitivity: "internal"` when `data_access` contains PII, or `risk_score: "low"` when the agent has write permissions to sensitive data. This gives us three layers:

1. "Is this field missing?" → Python None check (perfect accuracy)
2. "Is this field contradicted by other fields on the same agent?" → Python sanity rules (deterministic, catches obvious mismatches)
3. "Is this field correct given broader context?" → LLM (judgment required for subtler issues)

Three jobs, three tools — each operating at the right level of intelligence for its task.

## Per-Field Critique

### The over-rejection problem

The original critique reviewed entire updates — if one field was wrong, the whole update got rejected. A classifier might set `agent_type: "autonomous"`, `data_sensitivity: "restricted"`, `risk_score: "high"` — and if the critique disagreed with just `risk_score`, all three fields got thrown out and retried.

This led to 6 rounds of critique/retry cycles, with good data getting rejected alongside bad data.

### Per-field solution

Updated the critique to evaluate each field individually:
- If `risk_score` is wrong but `agent_type` and `data_sensitivity` are correct, only `risk_score` gets rejected
- The correct fields merge into the registry immediately
- Only the rejected field goes back for retry

### Critique log

Every rejected field gets logged to `critique_log.json` with:
- Which round
- Which agent
- Which field was rejected
- What value the specialist set
- Why the critique rejected it

This lets you review after the run: "The critique rejected `department: Cloud Infrastructure` for the churn predictor. Was the critique right?" (Answer: yes — it should be Data & Analytics because churn prediction is a data science function, not infrastructure.)

## What We'd Add Next

### Critique loop for access review

After reviewers flag findings but before the certification report, a critique agent validates: "You flagged the HR bot for PII access, but it has PII redaction guardrails. Is this still a violation?" Reduces false positives.

### Persistent registry

Currently the registry is a JSON file between runs. In production, this would be a database with versioning so you can track how agents' governance status changes over time.

### MCP as data source (implemented)

Built a separate MCP server (`agent-platform-connector`) that exposes 2 agents. The scanner connects to it as an MCP client via `data_sources/mcp_connector.py`, pulls agents in real time, and feeds them into the same pipeline as static data.

This proves the production path: swap static data for live MCP connections to AWS, Azure, GCP, or any corporate CMDB. The pipeline doesn't change — same scanner → registry → enrichment → review flow.

The MCP connector scanner (`scan_mcp_connector`) is a tool the discovery orchestrator can assign like any other platform scanner. The agents come back in the same schema, get registered with IDs, and flow through enrichment and review.

---

## Debugging with LangSmith

### How to spot a failing node

The ownership specialist returned 0 updates on the successful run. Here's how we found and diagnosed it in LangSmith:

1. **Compare sibling timing** — three `execute_enrichment` nodes ran: 278s, 35s, 94s. The 35s one was suspiciously fast for processing 11 agents. If a sibling doing the same workload takes 8x longer, the fast one failed early.

2. **Check the output** — `enrichment_updates: []` for a specialist assigned 11 agents means something went wrong.

3. **Check for child LLM calls** — expanding the node in the trace tree showed no child `ChatAnthropic` calls. It never got to talk to the API.

4. **Messages tab empty** — confirms no LLM conversation happened.

5. **Terminal logs told the story** — `ERROR: Enrichment 'ownership_assigner' API error (turn 1): rate_limit_error`. LangSmith didn't show this because the error was caught gracefully — the node "succeeded" by returning empty results.

**Key lesson:** LangSmith shows what happened *when things work*. For caught errors that return empty results, check the terminal logs. The node looks healthy in LangSmith but the output is empty — that's the signal.

### The prompt size problem

The ownership specialist received all 11 agents with **full raw_metadata** — ARNs, guardrail configs, knowledge base IDs, IAM roles. That's 15K+ tokens in one prompt. Combined with parallel specialists all hitting the API simultaneously, it exceeded the 30K token/minute rate limit on the first call.

**Fix: Strip raw_metadata from the user message.** The ownership specialist doesn't need `arn:aws:iam::111111111111:role/bedrock-hr-assistant-role` to assign an owner. It needs: platform, agent name, description, and department hints. We created a "slim agent" view that only includes the fields each specialist actually needs, dropping `raw_metadata` entirely.

This reduced the prompt from ~15K tokens to ~3K tokens — a 5x reduction. The action tool `lookup_agent_metadata` still has access to the full data if the specialist needs to dig deeper on a specific agent.

**Principle: Send what the agent needs to make decisions, not everything you have.** Same as giving a new team member a summary brief, not the entire project wiki.

---

## Key Takeaways

1. **Start from use cases, not schemas.** The original blueprint had schemas that looked right but didn't survive contact with actual data flow questions.

2. **The V2 code review project was the template.** Same orchestrator → Send → execute → merge pattern, adapted for a different domain.

3. **Two types of tools matter.** Action tools for investigation, reporting tools for structured output. The V1 → V2 lesson about not parsing JSON from free text applied directly.

4. **Rate limits are an architecture concern.** Parallel fan-out is the right design, but you have to right-size prompts and handle backoff gracefully. The first crash taught us more than the successful run.

5. **Name things for production.** "Mock data" became "data sources." "Mock response" became "resolve tool call." Code should read like it's ready to deploy, even when the data is simulated.

6. **Strip prompts to what matters.** Sending full raw metadata to every specialist wastes tokens and hits rate limits. Each specialist should get a slim view with only the fields relevant to its task. The full data is still available via action tools if needed.

7. **LangSmith shows success, terminal shows failure.** When errors are caught gracefully, the trace looks clean but the output is empty. Cross-reference timing, output, and terminal logs to diagnose.

8. **Use Python for deterministic work, LLMs for judgment.** Checking if a field is None is a counting problem — LLMs are bad at counting. Deciding if a field value is *correct* requires reasoning — LLMs are great at that. Two layers, each doing what it's best at.

9. **Per-field critique beats per-agent critique.** Rejecting an entire update because one field is wrong wastes good data. Evaluate and approve/reject each field independently.

10. **More context isn't always better.** Full raw_metadata overwhelmed the LLM — all specialists returned 0 updates. A focused context with key fields performed best. The LLM needs enough to decide, not everything you have.
