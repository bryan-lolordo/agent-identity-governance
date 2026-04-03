"""
Data sources for Agent Identity Security project.

Organized by phase:
- environment.py  — graph inputs (environment config, team directory, security policies)
- scanners.py     — scanner tool responses (per platform)
- enrichment.py   — enrichment tool responses (inventory, deployment records, data sources)
- review.py       — access review tool responses (invokers, invoker permissions)
"""
from data_sources.environment import ENVIRONMENT_CONFIG, TEAM_DIRECTORY, SECURITY_POLICIES
from data_sources.scanners import (
    SCAN_BEDROCK_AGENTS,
    SCAN_LAMBDA_FUNCTIONS,
    SCAN_SAGEMAKER_ENDPOINTS,
    SCAN_IAM_FOR_AI_PERMISSIONS,
    SCAN_COPILOT_STUDIO,
    SCAN_AZURE_OPENAI_DEPLOYMENTS,
    SCAN_LOGIC_APPS,
    SCAN_VERTEX_AGENTS,
    SCAN_CLOUD_FUNCTIONS,
    SCAN_EINSTEIN_BOTS,
    SCAN_AGENTFORCE,
    SCAN_SALESFORCE_FLOWS,
)
from data_sources.enrichment import (
    CHECK_DATA_SOURCES,
    CHECK_AGENT_INVENTORY,
    CHECK_DEPLOYMENT_RECORDS,
)
from data_sources.review import (
    GET_AGENT_INVOKERS,
    GET_INVOKER_PERMISSIONS,
)
