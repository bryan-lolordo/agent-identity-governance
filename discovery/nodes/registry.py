"""
Registry node — Phase 2: onboarding.

Takes raw_findings from all scanners, deduplicates, and assigns each agent
a unique ID (AIS-XXXXX). Converts RawFinding -> RegisteredAgent with
enrichment fields set to None.

Pure Python logic — no LLM needed.
"""
import logging
from state import DiscoveryState, RawFinding, RegisteredAgent

logger = logging.getLogger(__name__)


def _get_dedup_key(finding: RawFinding) -> str:
    """Generate a dedup key from a raw finding.

    Strategy: platform + best available identifier.
    - If agent_name exists, use platform::agent_name
    - Otherwise, use platform + key raw_metadata fields (ARN, resource ID, function name, etc.)
    """
    platform = finding.get("platform", "unknown")
    name = finding.get("agent_name")
    if name:
        return f"{platform}::{name}"

    metadata = finding.get("raw_metadata", {})

    # try common identifiers from raw_metadata
    for key in [
        "function_arn", "endpoint_arn", "resource_id", "function_id",
        "agent_id", "bot_id", "function_name", "endpoint_name",
        "workflow_name", "bot_name", "agent_name",
        "resource_identifier",
    ]:
        if key in metadata and metadata[key]:
            return f"{platform}::{metadata[key]}"

    # last resort — use the whole metadata as a frozen key
    return f"{platform}::{hash(str(sorted(metadata.items())))}"


def register_agents(state: DiscoveryState) -> dict:
    """Deduplicates raw findings and assigns unique agent IDs.

    Steps:
    1. Read raw_findings from state (accumulated from all scanners)
    2. Deduplicate by platform + identifying metadata
    3. Assign sequential IDs (AIS-00001, AIS-00002, ...)
    4. Convert RawFinding -> RegisteredAgent (enrichment fields = None)
    5. Return {"registry": [...]}
    """
    raw_findings = state.get("raw_findings", [])
    logger.info("Registry: processing %d raw findings", len(raw_findings))

    # deduplicate
    seen = {}
    for finding in raw_findings:
        key = _get_dedup_key(finding)
        if key not in seen:
            seen[key] = finding
        else:
            # merge: keep the version with more data
            existing = seen[key]
            for field in ["agent_name", "description", "permissions", "data_access", "invokers"]:
                if not existing.get(field) and finding.get(field):
                    existing[field] = finding[field]
            # merge raw_metadata
            existing_meta = existing.get("raw_metadata", {})
            new_meta = finding.get("raw_metadata", {})
            existing["raw_metadata"] = {**new_meta, **existing_meta}

    logger.info("Registry: %d unique agents after dedup (from %d findings)", len(seen), len(raw_findings))

    # assign IDs and build RegisteredAgent list
    registry = []
    for i, finding in enumerate(seen.values(), start=1):
        agent_id = f"AIS-{i:05d}"

        registered: RegisteredAgent = {
            # identity
            "agent_id": agent_id,
            "platform": finding.get("platform", "unknown"),
            "discovered_by": finding.get("discovered_by", "unknown"),
            "raw_metadata": finding.get("raw_metadata", {}),
            # from scanner (may be None)
            "agent_name": finding.get("agent_name"),
            "description": finding.get("description"),
            "permissions": finding.get("permissions"),
            "data_access": finding.get("data_access"),
            "invokers": finding.get("invokers"),
            # enrichment fields (all None until Phase 3)
            "agent_type": None,
            "data_sensitivity": None,
            "risk_score": None,
            "shadow_ai": None,
            "owner": None,
            "backup_owner": None,
            "department": None,
            "ownership_confidence": None,
        }
        registry.append(registered)
        logger.info(
            "Registered %s: %s (%s)",
            agent_id,
            finding.get("agent_name") or "unnamed",
            finding.get("platform"),
        )

    return {"registry": registry}
