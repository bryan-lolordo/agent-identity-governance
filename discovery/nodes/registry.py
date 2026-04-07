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


def _get_dedup_keys(finding: RawFinding) -> list[str]:
    """Generate ALL possible dedup keys for a raw finding.

    Returns multiple keys so that a named agent and an unnamed suspicious
    flag for the same resource will match on at least one key.

    For example, contract-summarizer reported via report_discovered_agent
    (key: azure::contract-summarizer) and via flag_suspicious_activity
    (key: azure::/subscriptions/.../contract-summarizer) will both match
    because they share the resource_id key.
    """
    platform = finding.get("platform", "unknown")
    keys = []

    # key from agent_name
    name = finding.get("agent_name")
    if name:
        keys.append(f"{platform}::{name}")

    # keys from raw_metadata identifiers
    metadata = finding.get("raw_metadata", {})
    if not isinstance(metadata, dict):
        metadata = {}
    for field in [
        "function_arn", "endpoint_arn", "resource_id", "function_id",
        "agent_id", "bot_id", "function_name", "endpoint_name",
        "workflow_name", "bot_name", "agent_name",
        "resource_identifier",
    ]:
        if field in metadata and metadata[field]:
            keys.append(f"{platform}::{metadata[field]}")

    # last resort — hash of metadata
    if not keys:
        keys.append(f"{platform}::{hash(str(sorted(metadata.items())))}")

    return keys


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

    # deduplicate — each finding generates multiple keys, any match = same agent
    seen_keys = {}  # key -> finding index
    unique_findings = []

    for finding in raw_findings:
        keys = _get_dedup_keys(finding)

        # check if any key matches an existing finding
        match_idx = None
        for key in keys:
            if key in seen_keys:
                match_idx = seen_keys[key]
                break

        if match_idx is not None:
            # merge: keep the version with more data
            existing = unique_findings[match_idx]
            for field in ["agent_name", "description", "permissions", "data_access", "invokers"]:
                if not existing.get(field) and finding.get(field):
                    existing[field] = finding[field]
            # merge raw_metadata
            existing_meta = existing.get("raw_metadata", {})
            new_meta = finding.get("raw_metadata", {})
            existing["raw_metadata"] = {**new_meta, **existing_meta}
            # register all keys for the merged finding
            for key in keys:
                seen_keys[key] = match_idx
        else:
            # new unique finding
            idx = len(unique_findings)
            unique_findings.append(finding)
            for key in keys:
                seen_keys[key] = idx

    logger.info("Registry: %d unique agents after dedup (from %d findings)", len(unique_findings), len(raw_findings))

    # assign IDs and build RegisteredAgent list
    registry = []
    for i, finding in enumerate(unique_findings, start=1):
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
            # enrichment fields — pre-filled if the platform provided them
            "agent_type": finding.get("agent_type"),
            "data_sensitivity": finding.get("data_sensitivity"),
            "risk_score": finding.get("risk_score"),
            "shadow_ai": finding.get("shadow_ai"),
            "owner": finding.get("owner"),
            "backup_owner": finding.get("backup_owner"),
            "department": finding.get("department"),
            "ownership_confidence": finding.get("ownership_confidence"),
            # NHI governance fields
            "access_mode": finding.get("access_mode"),
            "lifecycle_stage": "active",
            "credential_type": finding.get("credential_type"),
            "credential_expires": finding.get("credential_expires"),
        }
        registry.append(registered)
        logger.info(
            "Registered %s: %s (%s)",
            agent_id,
            finding.get("agent_name") or "unnamed",
            finding.get("platform"),
        )

    return {"registry": registry}
