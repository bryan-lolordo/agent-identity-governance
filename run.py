"""
Full pipeline — runs both graphs end to end.

Graph 1: Discovery & Enrichment → produces a completed registry
Graph 2: Access Review & Certification → reviews registry against policies

Usage:
    python run.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# fix Windows terminal encoding for LLM output with special characters
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import logging
from dotenv import load_dotenv
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)

from discovery.graph import graph_local as discovery_graph
from access_review.graph import graph_local as review_graph
from data_sources.environment import ENVIRONMENT_CONFIG, TEAM_DIRECTORY, SECURITY_POLICIES
from state import GOVERNANCE_CHECKLIST


def main():
    print("\n" + "=" * 70)
    print("  AGENT IDENTITY SECURITY — Full Pipeline")
    print("=" * 70)

    # ══════════════════════════════════════════
    # GRAPH 1: Discovery & Enrichment
    # ══════════════════════════════════════════

    print("\n" + "-" * 70)
    print("  PHASE: Discovery & Enrichment")
    print("-" * 70 + "\n")

    registry = None

    for chunk in discovery_graph.stream(
        {
            "environment_config": ENVIRONMENT_CONFIG,
            "team_directory": TEAM_DIRECTORY,
            "governance_checklist": GOVERNANCE_CHECKLIST,
        },
        config={"configurable": {"thread_id": "full-pipeline-discovery-1"}},
        stream_mode="updates",
    ):
        for node_name, node_output in chunk.items():
            if not node_output:
                print(f"\n-- {node_name} --")
                continue

            if node_name == "discovery_orchestrator":
                plan = node_output.get("scanner_plan", [])
                reasoning = node_output.get("plan_reasoning", "")
                print(f"\n-- {node_name} --")
                print(f"  Reasoning: {reasoning}")
                print(f"  Spawning {len(plan)} scanners")

            elif node_name == "execute_scanner":
                findings = node_output.get("raw_findings", [])
                print(f"\n-- {node_name} --")
                print(f"  Found {len(findings)} agents/suspects")

            elif node_name == "register_agents":
                reg = node_output.get("registry", [])
                print(f"\n-- {node_name} --")
                print(f"  Registered {len(reg)} agents")
                for a in reg:
                    name = a.get("agent_name") or "(unnamed)"
                    print(f"    {a['agent_id']}: {name} ({a['platform']})")

            elif node_name == "enrichment_orchestrator":
                plan = node_output.get("enrichment_plan") or []
                print(f"\n-- {node_name} --")
                if plan:
                    print(f"  Spawning {len(plan)} enrichment specialists")
                else:
                    print("  No enrichment needed")

            elif node_name == "execute_enrichment":
                updates = node_output.get("enrichment_updates", [])
                print(f"\n-- {node_name} --")
                print(f"  {len(updates)} updates produced")

            elif node_name == "critique_enrichments":
                approved = node_output.get("approved_updates") or []
                rejected = node_output.get("rejected_updates") or []
                retry = node_output.get("enrichment_retry_count", 0)
                print(f"\n-- {node_name} (round {retry + 1}) --")
                print(f"  {len(approved)} approved, {len(rejected)} rejected")
                for r in rejected:
                    aid = r.get("update", {}).get("agent_id", "?")
                    fb = r.get("feedback", "")[:100]
                    print(f"    REJECTED {aid}: {fb}")

            elif node_name == "merge_enrichments":
                registry = node_output.get("registry", [])
                unresolved = node_output.get("unresolved_gaps")
                print(f"\n-- {node_name} --")
                if unresolved:
                    print(f"  {len(unresolved)} agents still have gaps")
                else:
                    print("  All agents governed")

            elif node_name == "summarize":
                print(f"\n-- {node_name} --")
                print(f"\n{node_output.get('scan_summary', '')}\n")
                # capture registry from final state if not captured from merge
                if registry is None:
                    registry = node_output.get("registry", [])

            else:
                print(f"\n-- {node_name} --")

    if not registry:
        print("\n  ERROR: No registry produced by discovery. Cannot proceed to access review.")
        return

    # save registry for debugging / reuse
    registry_path = os.path.join(os.path.dirname(__file__), "registry_output.json")
    with open(registry_path, "w") as f:
        json.dump(registry, f, indent=2, default=str)
    print(f"\n  Registry saved to {registry_path}")

    # ══════════════════════════════════════════
    # GRAPH 2: Access Review & Certification
    # ══════════════════════════════════════════

    print("\n" + "-" * 70)
    print("  PHASE: Access Review & Certification")
    print("-" * 70 + "\n")

    for chunk in review_graph.stream(
        {
            "registry": registry,
            "security_policies": SECURITY_POLICIES,
        },
        config={"configurable": {"thread_id": "full-pipeline-review-1"}},
        stream_mode="updates",
    ):
        for node_name, node_output in chunk.items():
            if not node_output:
                print(f"\n-- {node_name} --")
                continue

            if node_name == "review_orchestrator":
                plan = node_output.get("review_plan", [])
                print(f"\n-- {node_name} --")
                print(f"  Spawning {len(plan)} reviewers")

            elif node_name == "execute_reviewer":
                findings = node_output.get("review_findings", [])
                print(f"\n-- {node_name} --")
                approved = sum(1 for f in findings if f.get("finding_type") == "approved")
                flagged = len(findings) - approved
                print(f"  {len(findings)} findings ({approved} approved, {flagged} flagged)")
                for f in findings:
                    if f.get("finding_type") != "approved":
                        print(f"    [{f.get('severity', '?').upper()}] {f.get('agent_id')}: {f.get('finding_type')}")

            elif node_name == "generate_certification_report":
                print(f"\n-- {node_name} --")
                print(f"\n{node_output.get('certification_report', '')}\n")

            else:
                print(f"\n-- {node_name} --")

    print("\n" + "=" * 70)
    print("  Full pipeline complete. View traces: https://smith.langchain.com")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
