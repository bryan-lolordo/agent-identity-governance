"""
Demo script — clean, non-technical output for presenting to stakeholders.

Shows each phase with a compiled summary:
1. "Here are the agents we found"
2. "Here's what was missing"
3. "Here's what the specialists filled in"
4. "Here's the quality review"
5. "Here's the final governance status"
6. "Here's the access review findings"
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import logging
from dotenv import load_dotenv
load_dotenv()

# suppress noisy logs — only show our demo output
logging.basicConfig(level=logging.WARNING)

from discovery.graph import graph_local as discovery_graph
from access_review.graph import graph_local as review_graph
from config.environment import ENVIRONMENT_CONFIG, TEAM_DIRECTORY, SECURITY_POLICIES
from state import GOVERNANCE_CHECKLIST


def print_header(text):
    print(f"\n{'=' * 70}")
    print(f"  {text}")
    print(f"{'=' * 70}\n")


def print_section(text):
    print(f"\n--- {text} ---\n")


def main():
    print_header("AGENT IDENTITY GOVERNANCE — Demo")

    # ══════════════════════════════════════════
    # PHASE 1: Discovery
    # ══════════════════════════════════════════

    print("  Starting discovery across AWS, Azure, GCP, Salesforce, and MCP connector...")
    print("  This will take a few minutes.\n")

    # track state across nodes
    registry_before = []
    registry_after = []
    enrichment_updates_total = []
    approved_total = []
    rejected_total = []
    review_findings_all = []

    for chunk in discovery_graph.stream(
        {
            "environment_config": ENVIRONMENT_CONFIG,
            "team_directory": TEAM_DIRECTORY,
            "governance_checklist": GOVERNANCE_CHECKLIST,
        },
        config={"configurable": {"thread_id": "demo-1"}},
        stream_mode="updates",
    ):
        for node_name, node_output in chunk.items():
            if not node_output:
                continue

            if node_name == "discovery_orchestrator":
                plan = node_output.get("scanner_plan", [])
                print(f"  Leader decided to spin up {len(plan)} scanners:")
                for spec in plan:
                    print(f"    - {spec['name']}")
                print()

            elif node_name == "execute_scanner":
                findings = node_output.get("raw_findings", [])
                for f in findings:
                    name = f.get("agent_name") or "(unnamed)"
                    platform = f.get("platform", "?")
                    suspicious = f.get("raw_metadata", {}).get("suspicious_flag", False)
                    label = " [SUSPICIOUS]" if suspicious else ""
                    print(f"    Found: {name} ({platform}){label}")

            elif node_name == "register_agents":
                registry_before = node_output.get("registry", [])
                print_section("AGENTS FOUND")
                print(f"  {len(registry_before)} agents discovered and registered:\n")
                print(f"  {'ID':<12} {'Name':<35} {'Platform':<12} {'Fields Filled'}")
                print(f"  {'-'*12} {'-'*35} {'-'*12} {'-'*13}")
                for agent in registry_before:
                    name = agent.get("agent_name") or "(unnamed)"
                    platform = agent.get("platform", "?")
                    filled = sum(1 for f in GOVERNANCE_CHECKLIST if agent.get(f) is not None)
                    print(f"  {agent['agent_id']:<12} {name:<35} {platform:<12} {filled}/{len(GOVERNANCE_CHECKLIST)}")
                print()
                complete = sum(1 for a in registry_before if all(a.get(f) is not None for f in GOVERNANCE_CHECKLIST))
                incomplete = len(registry_before) - complete
                print(f"  {complete} complete, {incomplete} need enrichment")

            elif node_name == "enrichment_orchestrator":
                plan = node_output.get("enrichment_plan") or []
                if plan:
                    print_section("ENRICHMENT PLAN")
                    print(f"  Leader analyzed gaps and created {len(plan)} specialists:\n")
                    for spec in plan:
                        batch = len(spec.get("agent_ids", []))
                        print(f"    - {spec['name']} ({batch} agents)")

            elif node_name == "execute_enrichment":
                updates = node_output.get("enrichment_updates", [])
                enrichment_updates_total.extend(updates)

            elif node_name == "critique_enrichments":
                approved = node_output.get("approved_updates") or []
                rejected = node_output.get("rejected_updates") or []
                approved_total.extend(approved)
                if rejected:
                    rejected_total.extend(rejected)

            elif node_name == "merge_enrichments":
                registry_after = node_output.get("registry", [])
                unresolved = node_output.get("unresolved_gaps")

                print_section("ENRICHMENT RESULTS")

                # show what was updated
                update_summary = {}
                for u in approved_total:
                    aid = u.get("agent_id", "?")
                    fields = [k for k in u if k != "agent_id" and u[k] is not None]
                    if aid not in update_summary:
                        update_summary[aid] = []
                    update_summary[aid].extend(fields)

                print(f"  {len(approved_total)} updates approved across {len(update_summary)} agents:\n")
                for aid, fields in update_summary.items():
                    agent = next((a for a in registry_after if a["agent_id"] == aid), {})
                    name = agent.get("agent_name") or "(unnamed)"
                    print(f"    {aid} ({name}):")
                    for field in set(fields):
                        value = agent.get(field, "?")
                        print(f"      {field}: {value}")
                    print()

                if rejected_total:
                    print(f"  {len(rejected_total)} fields were corrected by the quality reviewer")
                    print()

                # NHI identity summary
                print_section("NHI IDENTITY PROFILE")
                print(f"  {'ID':<12} {'Name':<28} {'Access Mode':<14} {'Lifecycle':<16} {'Credential':<16} {'Expires'}")
                print(f"  {'-'*12} {'-'*28} {'-'*14} {'-'*16} {'-'*16} {'-'*12}")
                for agent in registry_after:
                    name = (agent.get("agent_name") or "(unnamed)")[:27]
                    access = agent.get("access_mode") or "unknown"
                    lifecycle = agent.get("lifecycle_stage") or "unknown"
                    cred = agent.get("credential_type") or "unknown"
                    expires = agent.get("credential_expires") or "unknown"
                    print(f"  {agent['agent_id']:<12} {name:<28} {access:<14} {lifecycle:<16} {cred:<16} {expires}")

                # final status
                print_section("GOVERNANCE STATUS")
                complete = 0
                print(f"  {'ID':<12} {'Name':<35} {'Status':<12} {'Missing'}")
                print(f"  {'-'*12} {'-'*35} {'-'*12} {'-'*20}")
                for agent in registry_after:
                    name = agent.get("agent_name") or "(unnamed)"
                    missing = [f for f in GOVERNANCE_CHECKLIST if agent.get(f) is None]
                    if not missing:
                        complete += 1
                        print(f"  {agent['agent_id']:<12} {name:<35} {'COMPLETE':<12}")
                    else:
                        print(f"  {agent['agent_id']:<12} {name:<35} {'GAPS':<12} {', '.join(missing)}")
                print(f"\n  {complete}/{len(registry_after)} agents fully governed")

            elif node_name == "summarize":
                pass  # skip the LLM summary for the demo

    # save registry
    registry_path = os.path.join(os.path.dirname(__file__), "registry_output.json")
    with open(registry_path, "w") as f:
        json.dump(registry_after, f, indent=2, default=str)

    if not registry_after:
        print("\n  No registry produced. Stopping.")
        return

    # ══════════════════════════════════════════
    # PHASE 2: Access Review
    # ══════════════════════════════════════════

    print_header("ACCESS REVIEW")
    print("  Reviewing all agents against security policies...\n")

    for chunk in review_graph.stream(
        {
            "registry": registry_after,
            "security_policies": SECURITY_POLICIES,
        },
        config={"configurable": {"thread_id": "demo-review-1"}},
        stream_mode="updates",
    ):
        for node_name, node_output in chunk.items():
            if not node_output:
                continue

            if node_name == "review_orchestrator":
                plan = node_output.get("review_plan", [])
                print(f"  Leader created {len(plan)} reviewers:")
                for spec in plan:
                    print(f"    - {spec['name']}")
                print()

            elif node_name == "execute_reviewer":
                findings = node_output.get("review_findings", [])
                review_findings_all.extend(findings)

            elif node_name == "generate_certification_report":
                report = node_output.get("certification_report", "")

                print_section("ACCESS REVIEW FINDINGS")

                approved = [f for f in review_findings_all if f.get("finding_type") == "approved"]
                violations = [f for f in review_findings_all if f.get("finding_type") != "approved"]

                if approved:
                    print(f"  {len(approved)} agents approved:\n")
                    for f in approved:
                        print(f"    {f.get('agent_id')}: Access appropriate")
                    print()

                if violations:
                    print(f"  {len(violations)} violations found:\n")
                    # group by severity
                    by_severity = {}
                    for f in violations:
                        sev = f.get("severity", "unknown")
                        if sev not in by_severity:
                            by_severity[sev] = []
                        by_severity[sev].append(f)

                    for sev in ["critical", "high", "medium", "low"]:
                        if sev in by_severity:
                            print(f"  [{sev.upper()}]")
                            for f in by_severity[sev]:
                                agent_id = f.get("agent_id", "?")
                                ftype = f.get("finding_type", "?")
                                details = f.get("details", "")[:80]
                                print(f"    {agent_id}: {ftype} — {details}")
                            print()

                print_section("CERTIFICATION DECISION")
                # extract just the decision line from the report
                for line in report.split("\n"):
                    if "CERTIF" in line.upper() or "DO NOT" in line.upper() or "DENIED" in line.upper():
                        print(f"  {line.strip()}")
                        break
                else:
                    print("  See full report in LangSmith")

    print_header("Demo Complete")
    print(f"  Registry saved to {registry_path}")
    print(f"  Full traces available at https://smith.langchain.com")
    print()


if __name__ == "__main__":
    main()
