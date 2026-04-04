"""
Scanner tool responses — what each platform scanner returns when called.

Each dict is keyed by account/tenant/project/org ID.
Designed with specific scenarios for eval ground truth.
"""

# ---------------------------------------------------------------------------
# AWS
# ---------------------------------------------------------------------------

SCAN_BEDROCK_AGENTS = {
    "account_111111111111": [
        {
            "agent_name": "hr-benefits-assistant",
            "agent_id": "ABCD1234",
            "status": "ACTIVE",
            "description": "Answers employee questions about benefits, PTO policies, and open enrollment",
            "foundation_model": "anthropic.claude-sonnet-4-20250514",
            "created_date": "2025-11-15",
            "last_updated": "2026-02-10",
            "knowledge_bases": ["hr-policy-kb", "benefits-docs-kb"],
            "guardrails": ["content-filter-v1", "pii-redaction-v1"],
            "iam_role": "arn:aws:iam::111111111111:role/bedrock-hr-assistant-role",
            "permissions": ["bedrock:InvokeModel", "s3:GetObject"],
            "resource_policy_principals": [
                "arn:aws:iam::111111111111:role/hr-portal-role",
                "arn:aws:iam::111111111111:role/employee-self-service-role",
            ],
            "s3_buckets_accessible": ["acme-hr-docs", "acme-benefits-plans"],
            # pre-filled governance (registered, governed agent)
            "governance": {
                "agent_type": "copilot",
                "data_sensitivity": "internal",
                "risk_score": "low",
                "owner": "Emily Davis",
                "backup_owner": "Diane Martinez",
                "department": "Human Resources",
                "ownership_confidence": "high",
            },
        },
    ],
    "account_222222222222": [],
    "account_333333333333": [],
}

SCAN_LAMBDA_FUNCTIONS = {
    "account_111111111111": [
        # --- FALSE POSITIVE 1: Simple script, not an agent ---
        {
            "function_name": "pdf-thumbnail-generator",
            "function_arn": "arn:aws:lambda:us-east-1:111111111111:function:pdf-thumbnail-generator",
            "runtime": "python3.11",
            "last_modified": "2025-06-10",
            "last_invoked": "2026-04-01",
            "memory_size": 256,
            "timeout": 30,
            "environment_variables_flagged": ["OPENAI_API_KEY"],
            "iam_role": "arn:aws:iam::111111111111:role/lambda-pdf-role",
            "iam_permissions": ["s3:GetObject", "s3:PutObject"],
            "tags": {"team": "document-services"},
            "description": "Generates thumbnail previews for uploaded PDFs",
            "layers": ["Pillow-layer"],
            "note": "Has OPENAI_API_KEY in env vars but code only uses it for a one-time OCR call — not an agent, just a utility function",
        },
    ],
    "account_222222222222": [],
    "account_333333333333": [
        # --- AGENT 2: Rogue Lambda (shadow AI) ---
        {
            "function_name": "customer-churn-predictor",
            "function_arn": "arn:aws:lambda:us-east-1:333333333333:function:customer-churn-predictor",
            "runtime": "python3.11",
            "last_modified": "2026-03-15",
            "last_invoked": "2026-03-28",
            "memory_size": 512,
            "timeout": 300,
            "environment_variables_flagged": ["OPENAI_API_KEY"],
            "iam_role": "arn:aws:iam::333333333333:role/lambda-churn-role",
            "iam_permissions": ["s3:GetObject", "dynamodb:Query", "dynamodb:Scan"],
            "tags": {},
            "description": "",
            "layers": [],
        },
    ],
}

SCAN_SAGEMAKER_ENDPOINTS = {
    "account_111111111111": [
        # --- AGENT 3: SageMaker endpoint with PII access ---
        {
            "endpoint_name": "data-pipeline-processor",
            "endpoint_arn": "arn:aws:sagemaker:us-east-1:111111111111:endpoint/data-pipeline-processor",
            "status": "InService",
            "model_name": "acme-pii-extraction-v2",
            "instance_type": "ml.m5.xlarge",
            "created_date": "2025-09-20",
            "last_modified": "2026-01-08",
            "iam_role": "arn:aws:iam::111111111111:role/sagemaker-pipeline-role",
            "iam_permissions": [
                "s3:GetObject", "s3:PutObject",
                "dynamodb:Query", "dynamodb:PutItem",
                "kms:Decrypt",
            ],
            "s3_buckets_accessible": [
                "acme-customer-pii",
                "acme-transaction-records",
                "acme-ml-artifacts",
            ],
            "tags": {
                "team": "data-engineering",
                "project": "customer-insights",
            },
            "data_capture_enabled": False,
            "auto_scaling_enabled": True,
        },
    ],
    "account_222222222222": [],
    "account_333333333333": [],
}

SCAN_IAM_FOR_AI_PERMISSIONS = {
    "account_333333333333": [
        {
            "role_name": "lambda-churn-role",
            "role_arn": "arn:aws:iam::333333333333:role/lambda-churn-role",
            "attached_policies": ["AmazonS3ReadOnlyAccess", "AmazonDynamoDBFullAccess"],
            "ai_relevant_permissions": ["s3:GetObject", "dynamodb:*"],
            "note": "No Bedrock or SageMaker permissions — uses external OpenAI API via API key",
        },
    ],
}

# ---------------------------------------------------------------------------
# Azure
# ---------------------------------------------------------------------------

SCAN_COPILOT_STUDIO = {
    "acme-corp-tenant-001": [
        # --- AGENT 4: Copilot Studio (governed but over-permissioned) ---
        {
            "agent_name": "it-helpdesk-copilot",
            "agent_id": "copilot-studio-001",
            "status": "Published",
            "description": "Handles IT support tickets — password resets, software requests, VPN troubleshooting",
            "created_date": "2025-08-22",
            "last_modified": "2026-03-01",
            "created_by": "maria.chen@acme.com",
            "channels": ["Teams", "SharePoint"],
            "connected_data_sources": [
                "SharePoint: IT Knowledge Base",
                "SharePoint: HR Employee Directory",
                "Dataverse: IT Ticket System",
                "Dataverse: HR Employee Records",
            ],
            "authentication": "Azure AD SSO",
            "users_with_access": [
                "All Employees (via Teams)",
            ],
            "ai_model": "GPT-4o (Azure OpenAI)",
            "content_moderation": True,
            # pre-filled governance (has ownership, missing classification)
            "governance": {
                "owner": "Maria Chen",
                "backup_owner": "James Wilson",
                "department": "Enterprise Applications",
                "ownership_confidence": "high",
            },
        },
    ],
}

SCAN_AZURE_OPENAI_DEPLOYMENTS = {
    "acme-corp-tenant-001": [
        {
            "deployment_name": "acme-gpt4o-prod",
            "model": "gpt-4o",
            "status": "Active",
            "created_date": "2025-06-15",
            "resource_group": "rg-ai-services",
            "consumers": ["copilot-studio-001", "logic-app-contract-summarizer"],
            "rate_limit": "80K TPM",
        },
    ],
}

SCAN_LOGIC_APPS = {
    "acme-corp-tenant-001": [
        # --- AGENT 5: Logic App (shadow AI, no owner) ---
        {
            "workflow_name": "contract-summarizer",
            "resource_id": "/subscriptions/sub-001/resourceGroups/rg-legal/providers/Microsoft.Logic/workflows/contract-summarizer",
            "status": "Enabled",
            "created_date": "2026-02-01",
            "last_run": "2026-03-30",
            "trigger": "When a file is uploaded to SharePoint/Legal/Contracts",
            "actions": [
                "Parse PDF",
                "Call Azure OpenAI (acme-gpt4o-prod) — summarize contract",
                "Write summary to SharePoint/Legal/Summaries",
                "Send email to uploader with summary",
            ],
            "connections": [
                "SharePoint (Legal site)",
                "Azure OpenAI Service",
                "Outlook 365",
            ],
            "created_by": "unknown (service principal)",
            "tags": {},
        },
    ],
}

# ---------------------------------------------------------------------------
# GCP
# ---------------------------------------------------------------------------

SCAN_VERTEX_AGENTS = {
    "acme-analytics-prod": [
        # --- AGENT 6: Vertex AI agent (indirect access risk) ---
        {
            "agent_name": "customer-support-bot",
            "agent_id": "agent-vertex-001",
            "status": "ACTIVE",
            "description": "Helps support reps answer customer billing questions by querying account and transaction data",
            "model": "gemini-1.5-pro",
            "created_date": "2025-10-05",
            "last_modified": "2026-03-15",
            "tools_configured": [
                "BigQuery: acme-analytics-prod.billing.customer_accounts",
                "BigQuery: acme-analytics-prod.billing.transactions",
                "BigQuery: acme-analytics-prod.billing.payment_methods",
            ],
            "service_account": "support-bot-sa@acme-analytics-prod.iam.gserviceaccount.com",
            "service_account_permissions": [
                "bigquery.jobs.create",
                "bigquery.tables.getData",
                "storage.objects.get",
            ],
            "invokers": [
                "support-team@acme.com (Google Group — 50 members)",
                "support-leads@acme.com (Google Group — 5 members)",
            ],
            "audit_logging": False,
            # pre-filled governance (fully governed — tests skip enrichment path)
            "governance": {
                "agent_type": "copilot",
                "data_sensitivity": "restricted",
                "risk_score": "critical",
                "shadow_ai": False,
                "owner": "Jessica Taylor",
                "backup_owner": "Robert Chang",
                "department": "Customer Support",
                "ownership_confidence": "high",
            },
        },
    ],
}

SCAN_CLOUD_FUNCTIONS = {
    "acme-analytics-prod": [],
}

# ---------------------------------------------------------------------------
# Salesforce
# ---------------------------------------------------------------------------

SCAN_EINSTEIN_BOTS = {
    "00D5f000005XkKa": [
        # --- AGENT 9: Einstein Bot (over-permissioned + policy violation) ---
        {
            "bot_name": "case-routing-bot",
            "bot_id": "0Xx5f000000XYZABC",
            "status": "Active",
            "description": "Routes incoming support cases to the right team and auto-responds to common issues",
            "created_date": "2025-07-10",
            "last_modified": "2026-03-20",
            "created_by": "sarah.kim@acme.com",
            "channels": ["Web Chat", "Email-to-Case"],
            "connected_objects": [
                "Case (Read/Write)",
                "Contact (Read/Write)",
                "Account (Read)",
                "Customer_Financial_Data__c (Read)",
                "Internal_Notes__c (Read/Write)",
            ],
            "profiles_with_access": [
                "Support Agent",
                "Support Manager",
                "System Administrator",
            ],
            "einstein_model": "Einstein GPT",
            "interaction_logging": False,
            # pre-filled governance (has classification + ownership, missing shadow_ai)
            "governance": {
                "agent_type": "autonomous",
                "data_sensitivity": "confidential",
                "risk_score": "high",
                "owner": "David Park",
                "backup_owner": "Amanda Foster",
                "department": "CRM & Sales Operations",
                "ownership_confidence": "high",
            },
        },
    ],
}

SCAN_AGENTFORCE = {
    "00D5f000005XkKa": [],
}

SCAN_SALESFORCE_FLOWS = {
    "00D5f000005XkKa": [],
}
