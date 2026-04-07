# Agent Identity Governance System — Overview & IAM Concept Map

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        GRAPH 1: DISCOVERY & ENRICHMENT                  │
│                                                                         │
│  ┌──────────────────────┐                                               │
│  │ Discovery Orchestrator│─── Analyzes environment config                │
│  │  (LLM-driven)        │─── Decides which scanners to spin up          │
│  └──────────┬───────────┘                                               │
│             │                                                           │
│             ▼  fan-out                                                  │
│  ┌──────────┴───────────────────────────────────────────┐               │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌──────────┐   │               │
│  │  │   AWS   │ │  Azure  │ │   GCP   │ │Salesforce│ ...│  Parallel     │
│  │  │ Scanner │ │ Scanner │ │ Scanner │ │ Scanner  │    │  Scanners     │
│  │  └────┬────┘ └────┬────┘ └────┬────┘ └────┬─────┘   │               │
│  └───────┼───────────┼───────────┼───────────┼──────────┘               │
│          └───────────┴───────────┴───────────┘                          │
│                          │                                              │
│                          ▼                                              │
│               ┌─────────────────────┐                                   │
│               │   Register Agents   │─── Dedup, assign unique IDs       │
│               │                     │─── Sets lifecycle_stage = active   │
│               └──────────┬──────────┘                                   │
│                          │                                              │
│                          ▼                                              │
│              ┌───────────────────────┐                                  │
│              │Enrichment Orchestrator│─── Analyzes gaps in registry     │
│              │  (LLM-driven)        │─── Plans specialist agents        │
│              └──────────┬────────────┘                                  │
│                         │                                               │
│                         ▼  fan-out                                      │
│  ┌──────────────────────┴──────────────────────────────┐                │
│  │  ┌────────────┐ ┌───────────┐ ┌──────────────────┐  │               │
│  │  │ Classifier │ │ Ownership │ │ Risk / Credential│  │  Parallel     │
│  │  │ Specialist │ │ Assigner  │ │   Specialist     │  │  Specialists  │
│  │  └─────┬──────┘ └─────┬─────┘ └────────┬─────────┘  │               │
│  └────────┼──────────────┼────────────────┼─────────────┘               │
│           └──────────────┴────────────────┘                             │
│                          │                                              │
│                          ▼                                              │
│              ┌───────────────────────┐                                  │
│              │  Critique Enrichments │─── Quality gate                  │
│              │                       │─── Rejects bad fills (max 2x)   │
│              └──────────┬────────────┘                                  │
│                         │                                               │
│                    ┌────┴────┐                                          │
│                    ▼         ▼                                          │
│              ┌──────────┐  ┌──────────────┐                            │
│              │  Retry   │  │    Merge     │                             │
│              │ rejected │  │  Enrichments │                             │
│              └──────────┘  └──────┬───────┘                            │
│                                   │                                     │
│                                   ▼                                     │
│                          ┌──────────────┐                               │
│                          │  Summarize   │                               │
│                          └──────────────┘                               │
│                                                                         │
│  OUTPUT: registry_output.json (fully governed agent registry)           │
└─────────────────────────────────────────────────────────────────────────┘

                              │
                              ▼  registry feeds into...

┌─────────────────────────────────────────────────────────────────────────┐
│                     GRAPH 2: ACCESS REVIEW & CERTIFICATION              │
│                                                                         │
│              ┌───────────────────────┐                                  │
│              │  Review Orchestrator  │─── Analyzes registry + policies  │
│              │  (LLM-driven)        │─── Spins up reviewer specialists │
│              └──────────┬────────────┘                                  │
│                         │                                               │
│                         ▼  fan-out                                      │
│  ┌──────────────────────┴──────────────────────────────┐                │
│  │  ┌─────────────┐ ┌─────────────┐ ┌───────────────┐  │               │
│  │  │ Permission  │ │   Policy    │ │   Indirect    │  │  Parallel     │
│  │  │  Reviewer   │ │  Reviewer   │ │Access Reviewer│  │  Reviewers    │
│  │  └──────┬──────┘ └──────┬──────┘ └───────┬───────┘  │               │
│  └─────────┼───────────────┼────────────────┼───────────┘               │
│            └───────────────┴────────────────┘                           │
│                            │                                            │
│                            ▼                                            │
│              ┌──────────────────────────┐                               │
│              │ Certification Report     │─── Approve / Deny decision   │
│              │                          │─── Audit-ready output        │
│              └──────────────────────────┘                               │
│                                                                         │
│  OUTPUT: certification decision + findings by severity                  │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Step-by-Step System Walkthrough

> This walkthrough maps each step to **SailPoint's products** and **Ross's demo motion** (Section 02 of the study guide). The demo motion is: (1) SARAH discovers agents including shadow AI, (2) show what ungoverned agents look like, (3) show how AIS governs them, (4) hand the keys off. Steps 1–3 are the "SARAH hook." Steps 4–10 are "AIS governance." Steps 11–14 are "access certification and reporting."

### Phase 1: Discovery — "Use SARAH to discover and enumerate all agents including shadow AI"

> **SailPoint product:** SARAH (Shadow AI Remediation) + Agent Identity Security automated aggregation
>
> **Demo motion step 1:** "Use SARAH to discover and enumerate all agents including shadow AI"
>
> **Agent identity lifecycle stage:** Discovery

**1. Discovery Orchestrator decides which scanners to spin up**
- The orchestrator is an LLM (`discovery/nodes/orchestrator.py`)
- It reads `ENVIRONMENT_CONFIG` — the Acme Corp environment with AWS (3 accounts), Azure, GCP, Salesforce, and an MCP connector
- Based on that, it outputs a `scanner_plan`: a list of `AgentSpec` dicts, each describing a scanner to create (name, system prompt, which tools it can use, etc.)
- Example output: "I'll create an AWS scanner, Azure scanner, GCP scanner, Salesforce scanner, and an MCP scanner"
- **SailPoint equivalent:** AIS's automated agent aggregation — discovers agents across AWS, Azure, GCP, Salesforce, Copilot Studio, Databricks, Bedrock, Vertex AI, Agentforce, ServiceNow, Snowflake
- **IAM terms in play:** **NHI** (we're discovering non-human identities), **IGA** (this is the first step of identity governance — you can't govern what you can't see)

**2. Scanners fan out in parallel**
- LangGraph's `Send` mechanism launches each scanner simultaneously (`discovery/nodes/scanners.py`)
- Each scanner is its own LLM agent running in a tool-call loop
- The scanner LLM calls tools like `scan_bedrock_agents`, `scan_lambda_functions`, `scan_vertex_ai_agents`, etc.
- Those tools return data from `data_sources/agents.py` — the simulated platform responses
- The scanner can also call `flag_suspicious_activity` if it spots something unusual (like a Lambda with `OPENAI_API_KEY` in its environment variables)
- **SailPoint equivalent:** SARAH's shadow AI detection — flagging unsanctioned agents spun up outside corporate IT. The suspicious activity flagging mirrors how SARAH surfaces agents that weren't deployed through approved channels.
- **IAM terms in play:** **NHI** (each finding is a non-human identity), **Orphaned account** (agents with no tags, no owner = orphaned identities waiting to be exploited)

**3. Scanners produce RawFinding dicts**
- Each scanner's tool calls get extracted into `RawFinding` typed dicts
- Fields are filled based on what the platform provides — a well-governed Bedrock agent comes back with most fields filled, a rogue Lambda comes back with almost nothing (no name, no owner, no classification)
- All raw findings from all parallel scanners accumulate in state via the `operator.add` reducer
- **What this shows in the demo:** "Here are the agents we found" — the raw, unfiltered reality of what's running in the environment. Some governed, some completely unknown. This is the "show what ungoverned agents look like" moment from Ross's demo motion.
- **IAM terms in play:** **Entitlement** (each permission in the RawFinding is an entitlement that needs to be governed), **Blast radius** (agents with broad permissions = large blast radius if compromised)

### Phase 2: Registration — "Give each agent a unique identity"

> **SailPoint product:** Agent Identity Security — identity registration with full business context
>
> **Demo motion step 2:** "Show what ungoverned agents look like — excessive permissions, no owners, no audit trail"
>
> **Agent identity lifecycle stage:** Registration

**4. Registry node deduplicates and assigns IDs**
- This is pure Python — no LLM (`discovery/nodes/registry.py`)
- It generates multiple dedup keys per finding (platform + agent_name, platform + resource_id, platform + function_arn, etc.) so the same agent reported by two different scanner tools gets merged, not duplicated
- When merging duplicates, it keeps the version with more data filled in
- Each unique agent gets a sequential ID: `AIS-00001`, `AIS-00002`, ...
- Sets `lifecycle_stage = "active"` for every registered agent
- Outputs the `registry`: a list of `RegisteredAgent` dicts
- **SailPoint equivalent:** AIS's identity registration — each agent gets a unique identity enriched with business context. The ID assignment mirrors how AIS creates a governed identity record for every discovered agent.
- **What this shows in the demo:** The governance gaps are now visible. You can see exactly which agents have no owner, no classification, no risk score. This is the "excessive permissions, no owners, no audit trail" view from Ross's motion.
- **IAM terms in play:** **Lifecycle management** (lifecycle_stage = "active" is the first lifecycle transition — the agent formally exists as a governed identity), **Workload identity** (the unique AIS-XXXXX ID is the agent's identity — not a shared service account, a dedicated governed identity)

### Phase 3: Enrichment — "Context enrichment and ownership assignment"

> **SailPoint product:** AIS context enrichment + ownership assignment
>
> **Demo motion step 3 (part 1):** "Show how AIS governs them — registration, ownership"
>
> **Agent identity lifecycle stage:** Registration (completing the identity record)

**5. Enrichment orchestrator analyzes gaps**
- Two-layer system (`discovery/nodes/enrichment.py`):
  - **Layer 1 — Deterministic (Python), two passes:**
    - **Pass 1 — Missing fields:** Loops through every agent, checks each of the 11 governance checklist fields against `None`. Produces exact assignments: "AIS-00002 needs classifier, AIS-00002 needs ownership, AIS-00004 needs shadow_ai assessment"
    - **Pass 2 — Sanity checks on pre-filled data:** Validates scanner-provided values against the agent's own data. Catches mismatches like:
      - `data_sensitivity` is "internal" but `data_access` contains PII/financial resources
      - `risk_score` is "low" but agent has write permissions to sensitive data
      - `shadow_ai` is False but `raw_metadata` contains personal API keys (OPENAI_API_KEY, etc.)
      - Agent accesses sensitive data but audit logging is disabled
    - Suspect agents get added to the enrichment queue with the specific reason, so the specialist knows to re-evaluate those fields (not just fill blanks)
  - **Layer 2 — LLM orchestrator:** Gets the deterministic assignments (both missing and suspect) as mandatory constraints, plus the full registry context. It generates system prompts for each specialist and can optionally ADD agents to a specialist's batch
- Safety net: if the LLM forgets to include an agent the deterministic layer identified, the code patches it back in. If the LLM doesn't create a specialist at all, the code creates a minimal one
- **SailPoint equivalent:** AIS's automated gap analysis before enrichment — determining which agents need classification, ownership assignment, and shadow AI assessment
- **IAM terms in play:** **IGA** (governance requires complete, accurate data — this step ensures it), **Least privilege** (sanity checks catch agents whose risk/sensitivity classification understates their actual access — first step toward right-sizing)

**6. Enrichment specialists fan out in parallel**
- Same `Send` pattern as scanners — each specialist is its own LLM in a tool-call loop
- **Classifier specialist:** Calls `lookup_agent_metadata` and `check_data_sources` to understand each agent, then calls `classify_agent` to set `agent_type`, `data_sensitivity`, `risk_score` (and `agent_name`/`description` if missing)
- **Ownership specialist:** Calls `lookup_team_directory` to read the org chart, then calls `assign_owner` to set `owner`, `backup_owner`, `department`
- **Shadow AI specialist:** Calls `check_agent_inventory` and `check_deployment_records` to see if the agent is in any known registry, then calls `assess_shadow_ai` to set `shadow_ai: true/false`
- Each specialist produces `EnrichmentUpdate` dicts — partial updates keyed by agent_id
- **SailPoint equivalent:** AIS's context enrichment — automatically filling in business context (ownership, classification, risk) that the platform APIs don't provide. This is the step that transforms a raw discovery into a governed identity.
- **IAM terms in play:** **Ownership** (every agent gets a named human owner — no orphaned accounts), **Entitlement** (classification determines what entitlements are appropriate for the agent's function)
- **Exposure types addressed:**
  - **Exposure 1 (over-permissioned credentials):** Classification reveals which agents have access beyond their function
  - **Exposure 3 (orphaned credentials):** Ownership assignment ensures every agent has a human accountable for its lifecycle

**7. Critique enrichments (quality gate)**
- Another LLM reviews every enrichment update against the agent's raw metadata (`discovery/nodes/enrichment.py: critique_enrichments`)
- It checks each field individually — a wrong `risk_score` doesn't reject the whole update
- Example: "AIS-00003 was classified as risk_score: high, but it has PII access and write permissions — should be critical"
- Approved fields pass through, rejected fields get feedback
- **SailPoint equivalent:** Quality assurance on governance data — ensuring the enrichment is accurate before it becomes the authoritative record. In SailPoint's world, bad governance data is worse than no governance data because it creates false confidence.

**8. Retry or merge**
- If there are rejected fields and retries remain (max 2), a re-enrichment specialist gets spun up with the critique feedback baked into its system prompt
- The re-enrichment specialist only works on the rejected agents/fields
- After retry, it goes back through critique again
- Once approved (or max retries hit), proceeds to merge

**9. Merge enrichments into registry**
- Pure Python (`discovery/nodes/enrichment.py: merge_enrichments`)
- Applies all approved `EnrichmentUpdate` dicts to the registry by agent_id
- Checks for unresolved gaps — agents that still have `None` fields after enrichment
- Outputs the final enriched `registry`
- **What this shows in the demo:** Every agent now has a complete identity record — owner, classification, risk score, access mode, credential type. The "before and after" is visible: agents that came in as unknowns are now fully governed.
- **IAM terms in play:** **IGA** (the registry is now a governed identity store — every agent has a complete, validated identity record)

**10. Summarize**
- LLM generates a natural-language summary of the full discovery and enrichment process
- Registry gets saved to `registry_output.json`
- **SailPoint equivalent:** Governance reporting for CISOs — the executive summary that leadership needs to understand the state of their agent environment

### Phase 4: Access Certification — "Policy enforcement and access review"

> **SailPoint product:** AIS access certification + Data Access Security (DAS) over-permission reporting
>
> **Demo motion step 3 (part 2):** "Show how AIS governs them — access certification, policy enforcement"
>
> **Agent identity lifecycle stage:** Governance

**11. Review orchestrator plans reviewer specialists**
- LLM reads the completed registry + all 11 security policies (`access_review/nodes/review.py`)
- Decides which reviewer specialists to spin up and which agents each reviewer should check
- Example: "I'll create a permission reviewer for agents with broad access, a policy compliance reviewer for all agents, and an indirect access reviewer for agents with human invokers"
- **SailPoint equivalent:** AIS's access certification campaign — a structured review of every agent's entitlements against organizational security policies
- **IAM terms in play:** **Access certification** (this is a certification campaign — periodic review of who has access to what), **IGA** (the core IGA workflow: define policies, review access, enforce compliance)

**12. Reviewers fan out in parallel**
- Same `Send` pattern — each reviewer is an LLM in a tool-call loop
- Reviewers get the agent data (including `access_mode`, `lifecycle_stage`, `credential_type`, `credential_expires`) plus the full policy text
- **Action tools** let them gather more data:
  - `get_agent_permissions` — returns the agent's permissions and data access from the registry
  - `get_agent_invokers` — returns who can invoke this agent (from `data_sources/review.py`)
  - `get_invoker_permissions` — returns what permissions those humans have directly (from `data_sources/review.py`)
  - `get_security_policies` — returns the policy text
- **Reporting tools** record their findings:
  - `flag_excessive_permissions` — agent has more access than needed
  - `flag_policy_violation` — agent violates a specific policy (JIT, SoD, credential expiry, PII access, etc.)
  - `report_indirect_access` — a human gains permissions they don't directly have by invoking this agent
  - `approve_agent_access` — agent's access is appropriate
- **SailPoint equivalent:** Multiple AIS + DAS capabilities in one step:
  - **Permission review** = DAS over-permission reporting — showing when agents have access beyond what their function requires
  - **Policy review** = AIS policy enforcement — checking JIT access, SoD, credential expiry, PII governance
  - **Indirect access review** = DAS + Observability and Insights — the graph-based intelligence that maps identity relationships and access paths. This catches the "human invokes agent, gains permissions they don't directly have" escalation pattern
- **IAM terms in play:** **Least privilege** (flagging entitlements beyond what the agent's function requires), **JIT access** (Policy 9 — agents with standing access to restricted data should use JIT instead), **Separation of duties** (Policy 10 — no agent should have both read and write to financial systems), **Blast radius** (over-permissioned agents = larger blast radius if compromised), **Zero standing privilege** (the ideal state JIT enforcement pushes toward)
- **Exposure types addressed:**
  - **Exposure 1 (over-permissioned credentials):** Permission reviewer flags agents with broader access than their function requires — "the agent that should only access product docs has a credential that can reach HR records"
  - **Exposure 2 (inherited user credentials):** Indirect access reviewer traces human→agent→permission chains — "50 support reps gain access to billing.transactions by invoking this bot, but none of them have that access directly"

**13. Findings accumulate**
- Each reviewer's tool calls get extracted into `ReviewFinding` dicts with: `agent_id`, `finding_type`, `details`, `affected_permissions`, `recommendation`, `severity`, `human_identity` (for indirect access), `gained_permissions`
- All findings from all parallel reviewers accumulate via `operator.add`

**14. Certification report**
- LLM reads all findings + the full registry + policies (`access_review/nodes/report.py`)
- Generates an audit-ready report with:
  - Executive summary
  - Per-agent results table
  - Critical and high severity findings (detailed)
  - Indirect access paths discovered
  - Remediation recommendations (prioritized)
  - Policy compliance summary
  - Overall certification decision: **certify** / **certify with exceptions** / **do not certify**
- **SailPoint equivalent:** AIS governance reporting — the certification decision that a CISO needs. This is the deliverable that makes governance operational, not just a one-time scan.
- **IAM terms in play:** **Access certification** (the certification decision — certify, certify with exceptions, or do not certify), **Lifecycle management** (agents with critical violations move toward deprovisioning — the end of the lifecycle), **IGA** (the complete governance loop: discover → register → enrich → review → certify → remediate)
- **Demo motion step 4:** "Hand the keys off so customers can run the program themselves" — the certification report is the artifact that shows what running the program looks like week over week, not just at demo time.

### How the Three Exposure Types Map to the System

| Exposure | Where it's caught | Steps |
|---|---|---|
| **Exposure 1: Over-permissioned credentials** | Scanners discover the broad permissions. Enrichment classifies the data sensitivity. Reviewers flag the mismatch: "agent has access to HR records, finance data, and legal docs but only needs product documentation." | Steps 2–3 (discovery), 6 (classification), 12 (permission review) |
| **Exposure 2: Inherited user credentials** | Indirect access reviewer traces human→agent→permission chains. Finds that humans gain elevated permissions by invoking agents — "the agent acts with the finance director's full entitlements at machine speed." | Step 12 (indirect access review) |
| **Exposure 3: Orphaned credentials** | Ownership assignment ensures every agent has an accountable human. `lifecycle_stage` tracks whether the agent is active, under review, or needs deprovisioning. `credential_expires` flags non-expiring credentials. | Steps 6 (ownership), 4 (lifecycle), 12 (credential review) |

---

## Governance Checklist (11 fields — all must be filled for "good standing")

| Field | Description | Set by |
|---|---|---|
| `agent_name` | Human-readable name | Scanner or enrichment |
| `description` | What the agent does | Scanner or enrichment |
| `agent_type` | autonomous / copilot / workflow / script | Enrichment classifier |
| `data_sensitivity` | public / internal / confidential / restricted | Enrichment specialist |
| `risk_score` | low / medium / high / critical | Enrichment specialist |
| `shadow_ai` | true if unregistered / unmonitored | Scanner detection |
| `owner` | Primary human owner | Enrichment ownership assigner |
| `backup_owner` | Secondary owner | Enrichment ownership assigner |
| `department` | Owning department | Enrichment ownership assigner |
| `access_mode` | standing / jit / unknown | Scanner or enrichment specialist |
| `credential_type` | api_key / oauth_token / service_account / iam_role / unknown | Scanner or enrichment specialist |

### Additional Registry Fields (tracked but not in checklist)

| Field | Description | Set by |
|---|---|---|
| `lifecycle_stage` | provisioning / active / under_review / deprovisioning / retired | Registry node (auto-set to `active`), reviewers update |
| `credential_expires` | ISO date string or `"never"` | Scanner or enrichment specialist |

---

## Security Policies Enforced (11 policies)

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
| 9 | Restricted/confidential data agents should use JIT access, not standing permissions | JIT access enforcement |
| 10 | No agent may have both read AND write access to financial systems (separation of duties) | SoD policy enforcement |
| 11 | Agent credentials must have an expiration date; non-expiring credentials require exception approval | Credential lifecycle governance |

---

## Review Finding Types

| Finding | What it catches |
|---|---|
| `excessive_permissions` | Agent has more access than its function requires |
| `policy_violation` | Agent violates one of the 11 security policies |
| `indirect_access` | Human gains elevated permissions by invoking an agent |
| `approved` | Agent access is appropriate — no findings |

---

## NHI Identity Fields — Detail

### `access_mode` — Standing vs Just-in-Time Access

```
  standing ──── Agent holds persistent permissions 24/7
                "This Bedrock agent always has S3 read access"
                Flagged if accessing restricted/confidential data (Policy 9)

  jit ────────  Agent requests access only when needed, for a limited window
                "This agent gets temporary DB creds per-task, revoked after"
                Preferred for sensitive operations

  unknown ────  Access pattern not yet determined
                Enrichment specialist fills this in
```

**Where it maps in the system:**
- **Scanners** → detect access mode from platform metadata (IAM policies, token TTLs)
- **Enrichment specialists** → classify if scanner couldn't determine
- **Access reviewers** → flag `standing` access to restricted data as a Policy 9 violation

### `lifecycle_stage` — Identity Lifecycle Management

```
  provisioning ──→ active ──→ under_review ──→ deprovisioning ──→ retired
       │              │             │                 │               │
   Agent is being   Normal       Flagged by        Access being    Fully
   set up, creds   operation    access review      revoked        decommissioned
   being issued                 or incident
```

**Where it maps in the system:**
- **Registry node** → auto-sets `active` on registration (`discovery/nodes/registry.py`)
- **Access reviewers** → moves to `under_review` when violations found
- **Certification report** → recommends `deprovisioning` for critical violations

### `credential_type` — How the Agent Authenticates

```
  api_key ──────── Static key, often long-lived     Highest risk
  oauth_token ───── Token-based, may have refresh    Medium risk
  service_account ─ Cloud-native identity            Depends on scope
  iam_role ──────── Assumed role, temporary creds    Preferred
  unknown ──────── Not yet determined                Needs enrichment
```

**Where it maps in the system:**
- **Scanners** → detect from platform (IAM roles, key metadata, OAuth configs)
- **Enrichment specialists** → classify if scanner couldn't determine
- **Access reviewers** → flag `api_key` with `credential_expires: "never"` as critical (Policy 11)

### `credential_expires` — Credential Expiration

```
  "2026-07-01" ── Has an expiration date             Good
  "never" ─────── Never expires                      Flag for review (Policy 11)
  null ──────────  Not yet determined                 Needs enrichment
```

**Where it maps in the system:**
- **Scanners** → pull expiry from platform metadata
- **Access reviewers** → flag non-expiring credentials as Policy 11 violation

---

## Full Registry Entry (all fields)

```
{
    // --- Identity (set by registry node) ---
    "agent_id": "AIS-00001",
    "platform": "aws",
    "discovered_by": "aws_scanner",
    "raw_metadata": { ... },

    // --- From scanner (may be null) ---
    "agent_name": "hr-benefits-assistant",
    "description": "Handles employee benefits inquiries via Bedrock",
    "permissions": ["s3:GetObject", "dynamodb:Query", "bedrock:InvokeModel"],
    "data_access": ["employee-benefits-bucket", "hr-records-table"],
    "invokers": ["emily.davis@acme.com", "ryan.cooper@acme.com"],

    // --- Enrichment fields ---
    "agent_type": "copilot",
    "data_sensitivity": "confidential",
    "risk_score": "medium",
    "shadow_ai": false,
    "owner": "emily.davis@acme.com",
    "backup_owner": "ryan.cooper@acme.com",
    "department": "Human Resources",
    "ownership_confidence": "high",

    // --- NHI governance fields ---
    "access_mode": "standing",           // <-- JIT vs standing
    "lifecycle_stage": "active",         // <-- identity lifecycle
    "credential_type": "iam_role",       // <-- how it authenticates
    "credential_expires": "2026-07-01"   // <-- when creds expire
}
```

---

## IAM Concept → System Mapping (Quick Reference)

| IAM Concept | SailPoint Term | Where It Lives in This System |
|---|---|---|
| **NHI Discovery** | Non-Human Identity management | Graph 1 scanners find agents across all platforms |
| **Shadow AI** | Ungoverned identity detection | `shadow_ai` field + Policy 4 (48hr remediation) |
| **Access Certification** | Certification campaign | Graph 2 = a full certification campaign |
| **Ownership Accountability** | Identity ownership | `owner` + `backup_owner` fields + Policy 2 |
| **Least Privilege** | Entitlement right-sizing | Permission reviewers flag excessive access |
| **Indirect Access** | Privilege escalation via NHI | Indirect access reviewer traces human→agent→permission chains |
| **JIT Access** | Just-in-Time provisioning | `access_mode` field + Policy 9 |
| **Lifecycle Management** | Identity lifecycle | `lifecycle_stage` tracks provisioning → retired |
| **Separation of Duties** | SoD policy enforcement | Policy 10 blocks read+write on financial systems |
| **Credential Governance** | NHI credential management | `credential_type` + `credential_expires` + Policy 11 |

---

## File Reference

| File | Role |
|---|---|
| `state.py` | All TypedDict schemas — `RawFinding`, `RegisteredAgent`, `EnrichmentUpdate`, `ReviewFinding`, `GOVERNANCE_CHECKLIST` |
| `config/environment.py` | Environment config (Acme Corp), team directory, 11 security policies |
| `discovery/graph.py` | Graph 1 construction — discovery, registry, enrichment, critique loop |
| `discovery/nodes/orchestrator.py` | Discovery orchestrator — analyzes environment, plans scanners |
| `discovery/nodes/scanners.py` | Scanner execution — tool-call loop against simulated platform data |
| `discovery/nodes/registry.py` | Registry node — dedup, ID assignment, sets `lifecycle_stage = active` |
| `discovery/nodes/enrichment.py` | Enrichment orchestrator, specialists, critique, merge |
| `access_review/graph.py` | Graph 2 construction — review orchestrator, reviewers, report |
| `access_review/nodes/review.py` | Review orchestrator + reviewer execution — passes all NHI fields to reviewers |
| `access_review/nodes/report.py` | Certification report generation |
| `demo.py` | Stakeholder demo script — shows NHI identity profile table + governance status |

---

## The Interview Narrative

```
"This system demonstrates the core problem agentic AI creates for
enterprise security: agents act autonomously on behalf of humans
but don't have the same identity controls.

Graph 1 solves NHI discovery — finding every agent across cloud
platforms, including shadow AI, and building a governed registry
with ownership, classification, risk scoring, access mode, and
credential tracking.

Graph 2 solves access certification — reviewing every agent's
permissions against 11 security policies, including JIT access
enforcement, separation of duties, credential expiration, and
indirect privilege escalation where humans gain elevated access
by invoking agents.

Every agent has a lifecycle stage — active, under review,
deprovisioning — modeling the same identity lifecycle that
SailPoint manages for human identities, now applied to
non-human identities."
```
