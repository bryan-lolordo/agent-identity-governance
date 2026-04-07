"""
State schemas for Agent Identity Security project.

Graph 1 (Discovery & Enrichment):
  Phase 1 — Scanners fan out, report raw findings
  Phase 2 — Registry node deduplicates, assigns unique IDs
  Phase 3 — Orchestrator analyzes gaps, fans out enrichment specialists

Graph 2 (Access Review):
  Orchestrator fans out review specialists against completed registry
  Produces certification report with findings and remediation recommendations
"""
from typing import TypedDict, Annotated
import operator


def take_last(_, new):
    """Reducer that always takes the latest value (used for overwrite fields)."""
    return new


# ---------------------------------------------------------------------------
# Graph 1: Discovery & Enrichment
# ---------------------------------------------------------------------------

class RawFinding(TypedDict):
    """What a scanner reports. Fields are filled based on what the platform provides.
    A Bedrock agent comes back with everything. A rogue Lambda might only have platform + raw_metadata."""
    platform: str                        # REQUIRED — scanner knows where it scanned
    discovered_by: str                   # REQUIRED — scanner knows who it is
    raw_metadata: dict                   # REQUIRED — whatever the scanner actually pulled
    agent_name: str | None               # optional — rogue Lambda might not have one
    description: str | None              # optional
    permissions: list[str] | None        # optional — IAM might give us this
    data_access: list[str] | None        # optional
    invokers: list[str] | None           # optional — who can call this agent (for Graph 2)
    # governance fields — filled if the platform provides them
    agent_type: str | None               # optional — platform may classify this
    data_sensitivity: str | None         # optional
    risk_score: str | None               # optional
    shadow_ai: bool | None               # optional
    owner: str | None                    # optional — platform may have ownership tags
    backup_owner: str | None             # optional
    department: str | None               # optional
    ownership_confidence: str | None     # optional
    # NHI governance fields
    access_mode: str | None              # optional — standing | jit | unknown
    credential_type: str | None          # optional — api_key | oauth_token | service_account | iam_role | unknown
    credential_expires: str | None       # optional — ISO date string or "never"


class RegisteredAgent(TypedDict):
    """An agent after registry assigns a unique ID. Enrichment fields start
    as None and get filled by specialists in Phase 3."""
    # --- identity (set by registry node) ---
    agent_id: str                        # REQUIRED — assigned by registry node
    platform: str
    discovered_by: str
    raw_metadata: dict

    # --- from scanner (may be None) ---
    agent_name: str | None
    description: str | None
    permissions: list[str] | None
    data_access: list[str] | None
    invokers: list[str] | None

    # --- enrichment fields (filled by specialists) ---
    agent_type: str | None               # autonomous | copilot | workflow | script | undetermined
    data_sensitivity: str | None         # public | internal | confidential | restricted
    risk_score: str | None               # low | medium | high | critical
    shadow_ai: bool | None               # true if unregistered / unmonitored
    owner: str | None
    backup_owner: str | None
    department: str | None
    ownership_confidence: str | None     # high | low | unassignable
    # NHI governance fields
    access_mode: str | None              # standing | jit | unknown
    lifecycle_stage: str | None          # provisioning | active | under_review | deprovisioning | retired
    credential_type: str | None          # api_key | oauth_token | service_account | iam_role | unknown
    credential_expires: str | None       # ISO date string or "never"


class EnrichmentUpdate(TypedDict, total=False):
    """Partial update keyed by agent_id. Specialists return only the fields
    they are responsible for. Merge node applies these to the registry."""
    agent_id: str                        # REQUIRED — which agent to update
    agent_name: str
    description: str
    permissions: list[str]
    data_access: list[str]
    invokers: list[str]
    agent_type: str
    data_sensitivity: str
    risk_score: str
    shadow_ai: bool
    owner: str
    backup_owner: str
    department: str
    ownership_confidence: str
    access_mode: str
    lifecycle_stage: str
    credential_type: str
    credential_expires: str


class AgentSpec(TypedDict):
    """Specification for a dynamically spawned sub-agent.
    The orchestrator generates these — same pattern as V2 code review."""
    name: str                            # e.g., "classifier", "ownership_assigner"
    role: str                            # one-line description
    system_prompt: str                   # orchestrator generates this
    tools: list[str]                     # which tools this specialist can use
    agent_ids: list[str]                 # batch of agent IDs to work on
    context: str | None                  # custom observations from orchestrator


# --- Governance checklist (static required fields for "good standing") ---
GOVERNANCE_CHECKLIST = [
    "agent_name",
    "description",
    "agent_type",
    "data_sensitivity",
    "risk_score",
    "shadow_ai",
    "owner",
    "backup_owner",
    "department",
    "access_mode",
    "credential_type",
]


class DiscoveryState(TypedDict):
    # --- Input ---
    environment_config: str                                              # target environment description
    team_directory: str                                                  # org chart / team mappings

    # --- Phase 1: Discovery fan-out ---
    scanner_plan: Annotated[list[AgentSpec] | None, take_last]           # orchestrator's scanner specs
    plan_reasoning: Annotated[str | None, take_last]                     # why these scanners
    raw_findings: Annotated[list[RawFinding], operator.add]              # accumulates from parallel scanners

    # --- Phase 2: Registry (ID assignment + dedup) ---
    registry: list[RegisteredAgent]                                      # ID-stamped agents

    # --- Phase 3: Enrichment fan-out ---
    enrichment_plan: Annotated[list[AgentSpec] | None, take_last]        # orchestrator's enrichment specs
    enrichment_reasoning: Annotated[str | None, take_last]               # gap analysis summary
    enrichment_updates: Annotated[list[EnrichmentUpdate], operator.add]  # from specialists

    # --- Phase 3b: Enrichment critique ---
    approved_updates: Annotated[list[EnrichmentUpdate], operator.add]        # accumulates approved updates across critique rounds
    rejected_updates: Annotated[list[dict] | None, take_last]               # updates that failed + feedback
    enrichment_retry_count: int                                              # how many critique rounds so far

    # --- Governance ---
    governance_checklist: list[str]                                       # static required fields — initialize with GOVERNANCE_CHECKLIST
    unresolved_gaps: list[dict] | None                                   # agents still incomplete after enrichment

    # --- Output ---
    scan_summary: str | None                                             # final summary


# ---------------------------------------------------------------------------
# Graph 2: Access Review
# ---------------------------------------------------------------------------

class ReviewFinding(TypedDict):
    """A single finding from an access review specialist."""
    agent_id: str                        # which agent
    finding_type: str                    # excessive | policy_violation | indirect_access
    details: str                         # what was found
    affected_permissions: list[str]      # which permissions are problematic
    recommendation: str                  # revoke | downgrade | flag_for_review | approve
    severity: str                        # critical | high | medium | low
    # indirect access specific
    human_identity: str | None           # who gains access through this agent
    gained_permissions: list[str] | None # what they gain


class AccessReviewState(TypedDict):
    # --- Input ---
    registry: list[RegisteredAgent]                                      # completed registry from Graph 1
    security_policies: str                                               # access rules and constraints

    # --- Review orchestrator ---
    review_plan: Annotated[list[AgentSpec] | None, take_last]            # which reviewers to spin up
    review_reasoning: Annotated[str | None, take_last]                   # orchestrator's assessment

    # --- Review findings ---
    review_findings: Annotated[list[ReviewFinding], operator.add]        # from parallel reviewers

    # --- Output ---
    certification_report: str | None                                     # audit-ready report
