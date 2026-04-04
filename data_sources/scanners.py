"""
Scanner tool responses — what each platform scanner returns when called.

Each tool returns the agents for that platform from the central agent definitions.
The scanner LLM reads this data and reports it via report_discovered_agent.
"""
from data_sources.agents import AGENTS

# group agents by platform
_by_platform = {}
for agent in AGENTS:
    platform = agent["platform"]
    if platform not in _by_platform:
        _by_platform[platform] = []
    _by_platform[platform].append(agent)

# AWS tools — each returns the AWS agents
# In production these would be separate API calls (Bedrock, Lambda, SageMaker)
# For now they all return the same pool — the scanner LLM sees all AWS agents
SCAN_BEDROCK_AGENTS = {"account_111111111111": _by_platform.get("aws", [])}
SCAN_LAMBDA_FUNCTIONS = {"account_111111111111": [], "account_222222222222": [], "account_333333333333": []}
SCAN_SAGEMAKER_ENDPOINTS = {"account_111111111111": [], "account_222222222222": [], "account_333333333333": []}
SCAN_IAM_FOR_AI_PERMISSIONS = {"account_333333333333": []}

# Azure tools
SCAN_COPILOT_STUDIO = {"acme-corp-tenant-001": _by_platform.get("azure", [])}
SCAN_AZURE_OPENAI_DEPLOYMENTS = {"acme-corp-tenant-001": []}
SCAN_LOGIC_APPS = {"acme-corp-tenant-001": []}

# GCP tools
SCAN_VERTEX_AGENTS = {"acme-analytics-prod": _by_platform.get("gcp", [])}
SCAN_CLOUD_FUNCTIONS = {"acme-analytics-prod": []}

# Salesforce tools
SCAN_EINSTEIN_BOTS = {"00D5f000005XkKa": _by_platform.get("salesforce", [])}
SCAN_AGENTFORCE = {"00D5f000005XkKa": []}
SCAN_SALESFORCE_FLOWS = {"00D5f000005XkKa": []}
