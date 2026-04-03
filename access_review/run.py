"""
Entry point for running the Access Review & Certification graph with streaming output.

Takes the completed registry from Graph 1 and reviews access against policies.

Usage:
    python -m access_review.run

Note: In production, this would receive the registry from Graph 1's output.
For demo purposes, you can run discovery first and pipe the registry in,
or use a saved registry from a previous run.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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

from access_review.graph import graph_local as graph
from data_sources.environment import SECURITY_POLICIES


def main(registry: list[dict] | None = None):
    """Run access review. Pass registry from Graph 1, or it will use a demo registry."""

    if registry is None:
        print("\n  No registry provided — run discovery first (python -m discovery.run)")
        print("  Or pass a registry list to main(registry=[...])")
        return

    print("\n" + "=" * 70)
    print("  AGENT IDENTITY SECURITY — Access Review & Certification")
    print("=" * 70 + "\n")
    print(f"  Reviewing {len(registry)} agents against security policies\n")

    for chunk in graph.stream(
        {
            "registry": registry,
            "security_policies": SECURITY_POLICIES,
        },
        config={"configurable": {"thread_id": "review-demo-1"}},
        stream_mode="updates",
    ):
        for node_name, node_output in chunk.items():
            if not node_output:
                print(f"\n-- {node_name} --")
                continue

            # ── Review Orchestrator ──

            if node_name == "review_orchestrator":
                plan = node_output.get("review_plan", [])
                reasoning = node_output.get("review_reasoning", "")
                print(f"\n-- {node_name} --")
                print(f"  Reasoning: {reasoning}")
                print(f"  Spawning {len(plan)} reviewers in parallel:")
                for spec in plan:
                    batch_size = len(spec.get("agent_ids", []))
                    print(f"    - {spec['name']} — {spec['role']} ({batch_size} agents)")
                    print(f"      tools: {spec.get('tools', [])}")

            # ── Review Execution ──

            elif node_name == "execute_reviewer":
                findings = node_output.get("review_findings", [])
                print(f"\n-- {node_name} --")
                print(f"  Reported {len(findings)} findings:")
                for f in findings:
                    agent_id = f.get("agent_id", "?")
                    finding_type = f.get("finding_type", "?")
                    severity = f.get("severity", "?")

                    if finding_type == "approved":
                        print(f"    {agent_id}: APPROVED — {f.get('details', '')[:100]}")
                    else:
                        rec = f.get("recommendation", "?")
                        print(f"    {agent_id}: [{severity.upper()}] {finding_type} — {rec}")
                        if f.get("details"):
                            print(f"      {f['details'][:120]}")
                        if f.get("human_identity"):
                            print(f"      Indirect access: {f['human_identity']} gains {f.get('gained_permissions', [])}")

            # ── Certification Report ──

            elif node_name == "generate_certification_report":
                report = node_output.get("certification_report", "")
                print(f"\n-- {node_name} --")
                print(f"\n{report}\n")

            else:
                print(f"\n-- {node_name} --")

    print("\n" + "=" * 70)
    print("  Access review complete. View full trace: https://smith.langchain.com")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    # check if a registry JSON file was passed as argument
    if len(sys.argv) > 1:
        registry_path = sys.argv[1]
        with open(registry_path, "r") as f:
            registry = json.load(f)
        main(registry=registry)
    else:
        main()
