"""
Evaluation harness for Agent Identity Security.

Runs both graphs and scores outputs against ground truth using LangSmith.

Usage:
    python -m evals.run_eval
"""
import sys
import os
import itertools
import logging
from uuid import uuid4

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

import langsmith
from langsmith.evaluation import evaluate

from discovery.graph import graph as discovery_graph
from access_review.graph import graph as review_graph
from data_sources.environment import ENVIRONMENT_CONFIG, TEAM_DIRECTORY, SECURITY_POLICIES
from state import GOVERNANCE_CHECKLIST
from evals.dataset import create_or_get_dataset
from evals.evaluators import (
    detection_recall,
    shadow_ai_accuracy,
    false_positive_rate,
    ownership_accuracy,
    violation_detection,
    indirect_access_detection,
    remediation_quality,
)


# ────────────────────────────────────────────
# Graph wrappers — turn stream-based graphs into callables for evaluate()
# ────────────────────────────────────────────

def make_discovery_target():
    """Wrap the discovery graph as a callable for LangSmith evaluate()."""
    counter = itertools.count()

    def target(inputs: dict) -> dict:
        thread_id = f"eval-discovery-{next(counter)}-{uuid4().hex[:8]}"

        initial_state = {
            "environment_config": ENVIRONMENT_CONFIG,
            "team_directory": TEAM_DIRECTORY,
            "governance_checklist": GOVERNANCE_CHECKLIST,
        }

        final_state = {
            "raw_findings": [],
            "enrichment_updates": [],
        }

        for chunk in discovery_graph.stream(
            initial_state,
            config={"configurable": {"thread_id": thread_id}},
            stream_mode="updates",
        ):
            for node_name, node_output in chunk.items():
                if not node_output:
                    continue
                for key, value in node_output.items():
                    if key in ("raw_findings", "enrichment_updates") and isinstance(value, list):
                        final_state.setdefault(key, []).extend(value)
                    else:
                        final_state[key] = value

        return final_state

    return target


def make_review_target(registry: list[dict]):
    """Wrap the access review graph as a callable for LangSmith evaluate()."""
    counter = itertools.count()

    def target(inputs: dict) -> dict:
        thread_id = f"eval-review-{next(counter)}-{uuid4().hex[:8]}"

        initial_state = {
            "registry": registry,
            "security_policies": SECURITY_POLICIES,
        }

        final_state = {
            "review_findings": [],
        }

        for chunk in review_graph.stream(
            initial_state,
            config={"configurable": {"thread_id": thread_id}},
            stream_mode="updates",
        ):
            for node_name, node_output in chunk.items():
                if not node_output:
                    continue
                for key, value in node_output.items():
                    if key == "review_findings" and isinstance(value, list):
                        final_state.setdefault(key, []).extend(value)
                    else:
                        final_state[key] = value

        return final_state

    return target


# ────────────────────────────────────────────
# Results display
# ────────────────────────────────────────────

def print_results(label: str, results_list):
    """Print evaluation results in a table."""
    print(f"\n{'=' * 60}")
    print(f"  {label}")
    print(f"{'=' * 60}")

    header = f"  {'Metric':<30} {'Score':>8} {'Comment'}"
    print(header)
    print(f"  {'-' * 56}")

    for result in results_list:
        eval_results = result.get("evaluation_results", {})
        for er in eval_results.get("results", []):
            score_str = f"{er.score:.2f}" if er.score is not None else "N/A"
            comment = (er.comment or "")[:60]
            print(f"  {er.key:<30} {score_str:>8}   {comment}")

    print()


# ────────────────────────────────────────────
# Main
# ────────────────────────────────────────────

def main():
    print("\n" + "=" * 60)
    print("  AGENT IDENTITY SECURITY — Evaluation Suite")
    print("=" * 60)

    # 1. set up LangSmith dataset
    ls_client = langsmith.Client()
    dataset_name = create_or_get_dataset(ls_client)

    # 2. run Graph 1 (Discovery) evaluation
    print("\n--- Running Discovery evaluation ---")
    discovery_target = make_discovery_target()
    discovery_evaluators = [
        detection_recall,
        shadow_ai_accuracy,
        false_positive_rate,
        ownership_accuracy,
    ]

    discovery_results = evaluate(
        discovery_target,
        data=dataset_name,
        evaluators=discovery_evaluators,
        experiment_prefix="agent-identity-discovery",
        max_concurrency=1,
    )

    # extract registry from discovery results for Graph 2
    registry = None
    for result in discovery_results:
        run = result.get("run")
        if run and run.outputs and run.outputs.get("registry"):
            registry = run.outputs["registry"]
            break

    if not registry:
        print("\n  WARNING: Discovery produced no registry. Skipping access review eval.")
        print("  Check the discovery run for errors.")
        return

    # 3. run Graph 2 (Access Review) evaluation
    print("\n--- Running Access Review evaluation ---")
    review_target = make_review_target(registry)
    review_evaluators = [
        violation_detection,
        indirect_access_detection,
        remediation_quality,
    ]

    review_results = evaluate(
        review_target,
        data=dataset_name,
        evaluators=review_evaluators,
        experiment_prefix="agent-identity-access-review",
        max_concurrency=1,
    )

    # 4. print results
    try:
        print_results("DISCOVERY RESULTS", list(discovery_results))
        print_results("ACCESS REVIEW RESULTS", list(review_results))
    except Exception as e:
        logger.warning("Could not display results: %s", e)
        print("\nResults are available in the LangSmith dashboard.")

    print("\nView experiments: https://smith.langchain.com")
    print("Done.\n")


if __name__ == "__main__":
    main()
