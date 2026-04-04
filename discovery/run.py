"""
Entry point for running the Discovery & Enrichment graph with streaming output.

Usage:
    python -m discovery.run
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import logging
from dotenv import load_dotenv
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)

from discovery.graph import graph_local as graph
from config.environment import ENVIRONMENT_CONFIG, TEAM_DIRECTORY
from state import GOVERNANCE_CHECKLIST


def main():
    print("\n" + "=" * 70)
    print("  AGENT IDENTITY SECURITY — Discovery & Enrichment")
    print("=" * 70 + "\n")

    final_registry = []

    for chunk in graph.stream(
        {
            "environment_config": ENVIRONMENT_CONFIG,
            "team_directory": TEAM_DIRECTORY,
            "governance_checklist": GOVERNANCE_CHECKLIST,
        },
        config={"configurable": {"thread_id": "discovery-demo-1"}},
        stream_mode="updates",
    ):
        for node_name, node_output in chunk.items():
            if not node_output:
                print(f"\n-- {node_name} --")
                continue

            # ── Phase 1: Discovery ──

            if node_name == "discovery_orchestrator":
                plan = node_output.get("scanner_plan", [])
                reasoning = node_output.get("plan_reasoning", "")
                print(f"\n-- {node_name} --")
                print(f"  Reasoning: {reasoning}")
                print(f"  Spawning {len(plan)} scanners in parallel:")
                for spec in plan:
                    print(f"    - {spec['name']} — {spec['role']}")
                    print(f"      tools: {spec.get('tools', [])}")
                    if spec.get("context"):
                        print(f"      context: {spec['context']}")

            elif node_name == "execute_scanner":
                findings = node_output.get("raw_findings", [])
                print(f"\n-- {node_name} --")
                print(f"  Reported {len(findings)} findings:")
                for f in findings:
                    name = f.get("agent_name") or "(unnamed)"
                    platform = f.get("platform", "?")
                    is_suspicious = f.get("raw_metadata", {}).get("suspicious_flag", False)
                    label = " [SUSPICIOUS]" if is_suspicious else ""
                    print(f"    - {name} ({platform}){label}")

            # ── Phase 2: Registry ──

            elif node_name == "register_agents":
                registry = node_output.get("registry", [])
                print(f"\n-- {node_name} --")
                print(f"  Registered {len(registry)} agents:")
                for agent in registry:
                    name = agent.get("agent_name") or "(unnamed)"
                    print(f"    {agent['agent_id']}: {name} ({agent['platform']})")

            # ── Phase 3: Enrichment ──

            elif node_name == "enrichment_orchestrator":
                plan = node_output.get("enrichment_plan") or []
                reasoning = node_output.get("enrichment_reasoning", "")
                print(f"\n-- {node_name} --")
                print(f"  Reasoning: {reasoning}")
                if plan:
                    print(f"  Spawning {len(plan)} specialists in parallel:")
                    for spec in plan:
                        batch_size = len(spec.get("agent_ids", []))
                        print(f"    - {spec['name']} — {spec['role']} ({batch_size} agents)")
                        print(f"      tools: {spec.get('tools', [])}")
                else:
                    print("  No enrichment needed — all agents complete.")

            elif node_name == "execute_enrichment":
                updates = node_output.get("enrichment_updates", [])
                print(f"\n-- {node_name} --")
                print(f"  Produced {len(updates)} updates:")
                for u in updates:
                    fields = [k for k in u if k != "agent_id" and u[k] is not None]
                    print(f"    {u.get('agent_id', '?')}: updated {', '.join(fields)}")

            elif node_name == "merge_enrichments":
                registry = node_output.get("registry", [])
                unresolved = node_output.get("unresolved_gaps")
                print(f"\n-- {node_name} --")
                print(f"  Registry updated ({len(registry)} agents)")
                if unresolved:
                    print(f"  WARNING: {len(unresolved)} agents still have gaps:")
                    for gap in unresolved:
                        print(f"    {gap['agent_id']} ({gap['agent_name']}): missing {', '.join(gap['missing_fields'])}")
                else:
                    print("  All agents meet governance checklist.")

            # ── Output ──

            elif node_name == "summarize":
                summary = node_output.get("scan_summary", "")
                print(f"\n-- {node_name} --")
                print(f"\n{summary}\n")

            # capture registry from merge for saving
            if node_name == "merge_enrichments":
                final_registry = node_output.get("registry", [])

            else:
                print(f"\n-- {node_name} --")

    # save registry
    import json
    if final_registry:
        registry_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "registry_output.json")
        with open(registry_path, "w") as f:
            json.dump(final_registry, f, indent=2, default=str)
        print(f"\n  Registry saved to {registry_path}")

    print("\n" + "=" * 70)
    print("  Discovery complete. View full trace: https://smith.langchain.com")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
