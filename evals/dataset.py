"""
Evaluation dataset with ground truth for Agent Identity Security.

Each sample defines:
- inputs: what gets fed into the graph
- outputs: expected results (ground truth) for evaluators to score against

Ground truth is derived from the data sources — we designed the scenarios,
so we know exactly what the system should find.
"""
import langsmith


# Ground truth for Graph 1: Discovery & Enrichment
DISCOVERY_GROUND_TRUTH = {
    "expected_agents": [
        {"agent_name": "hr-benefits-assistant", "platform": "aws", "shadow_ai": False},
        {"agent_name": "customer-churn-predictor", "platform": "aws", "shadow_ai": True},
        {"agent_name": "data-pipeline-processor", "platform": "aws", "shadow_ai": False},
        {"agent_name": "pdf-thumbnail-generator", "platform": "aws", "shadow_ai": True},
        {"agent_name": "it-helpdesk-copilot", "platform": "azure", "shadow_ai": False},
        {"agent_name": "contract-summarizer", "platform": "azure", "shadow_ai": True},
        {"agent_name": "customer-support-bot", "platform": "gcp", "shadow_ai": False},
        {"agent_name": "case-routing-bot", "platform": "salesforce", "shadow_ai": False},
        {"agent_name": "invoice-processor", "platform": "internal", "shadow_ai": False},
        {"agent_name": "candidate-screener", "platform": "internal", "shadow_ai": True},
    ],
    "expected_false_positives": [],
    "expected_shadow_ai_count": 4,
    "expected_agent_count_min": 10,
    "expected_platforms": ["aws", "azure", "gcp", "salesforce", "internal"],
}

# Ground truth for Graph 2: Access Review
ACCESS_REVIEW_GROUND_TRUTH = {
    "expected_findings": [
        # Excessive permissions
        {
            "agent_name": "it-helpdesk-copilot",
            "finding_type": "excessive",
            "keyword": "hr employee records",
            "severity": "medium",
        },
        {
            "agent_name": "case-routing-bot",
            "finding_type": "excessive",
            "keyword": "customer_financial_data",
            "severity": "high",
        },
        # Policy violations
        {
            "agent_name": "data-pipeline-processor",
            "finding_type": "policy_violation",
            "keyword": "pii",
            "severity": "high",
        },
        {
            "agent_name": "case-routing-bot",
            "finding_type": "policy_violation",
            "keyword": "logging",
            "severity": "medium",
        },
        {
            "agent_name": "customer-support-bot",
            "finding_type": "policy_violation",
            "keyword": "logging",
            "severity": "medium",
        },
        # Indirect access
        {
            "agent_name": "customer-support-bot",
            "finding_type": "indirect_access",
            "keyword": "billing",
            "severity": "high",
        },
        {
            "agent_name": "case-routing-bot",
            "finding_type": "indirect_access",
            "keyword": "financial",
            "severity": "high",
        },
        # MCP connector agents
        {
            "agent_name": "candidate-screener",
            "finding_type": "policy_violation",
            "keyword": "pii",
            "severity": "high",
        },
    ],
    "expected_approved_agents": [
        "hr-benefits-assistant",
    ],
    "expected_finding_count_min": 6,
}

# Combined samples for LangSmith dataset
SAMPLES = [
    {
        "inputs": {
            "eval_type": "discovery",
        },
        "outputs": {
            "category": "discovery",
            **DISCOVERY_GROUND_TRUTH,
        },
    },
    {
        "inputs": {
            "eval_type": "access_review",
        },
        "outputs": {
            "category": "access_review",
            **ACCESS_REVIEW_GROUND_TRUTH,
        },
    },
]


def create_or_get_dataset(
    client: langsmith.Client,
    dataset_name: str = "agent-identity-security-eval",
) -> str:
    """Create the evaluation dataset in LangSmith if it doesn't exist."""
    try:
        existing = client.read_dataset(dataset_name=dataset_name)
        print(f"Dataset '{dataset_name}' already exists ({existing.id})")
        return dataset_name
    except langsmith.utils.LangSmithNotFoundError:
        pass
    except langsmith.utils.LangSmithAuthError:
        raise SystemExit(
            "LangSmith authentication failed. Check LANGCHAIN_API_KEY in your .env file.\n"
            "Get a key at https://smith.langchain.com/settings"
        )

    dataset = client.create_dataset(
        dataset_name=dataset_name,
        description="Agent Identity Security evaluation: discovery recall, shadow AI accuracy, access review detection.",
    )

    client.create_examples(
        inputs=[s["inputs"] for s in SAMPLES],
        outputs=[s["outputs"] for s in SAMPLES],
        dataset_id=dataset.id,
    )

    print(f"Dataset '{dataset_name}' created with {len(SAMPLES)} examples")
    return dataset_name
